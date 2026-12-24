"""Internal audit core: audit universe/plan, control-testing checklists,
findings register, management-action tracking, evidence inventory
(references/hashes only), report builder. Stdlib only, no network.

All inputs are user-supplied JSON. Missing fields are unavailable with a
reason, never invented. This tool organises audit work; it provides NO
assurance, opinion, or certification, and it does not test controls
itself - results are whatever the auditor recorded.
"""
from __future__ import annotations

import json
import re
from collections import Counter
from datetime import date
from pathlib import Path

SEVERITIES = ("critical", "high", "medium", "low")
FORBIDDEN_EVIDENCE_KEYS = {"content", "body", "data", "password", "secret",
                           "token", "api_key", "private_key", "seed"}
SHA256_RE = re.compile(r"^[0-9a-fA-F]{64}$")
INDEPENDENCE_NOTE = (
    "Independence: internal audit must be organisationally independent of "
    "the activities it audits and report to a level that can act on "
    "findings. This tool records work; it cannot create or verify that "
    "independence, and nothing here is an assurance opinion.")


def _unavailable(reason):
    return {"value": None, "available": False, "reason": reason}


def load_audit(path):
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError("audit file must be a JSON object")
    out = {"_label": data.get("_label"),
           "universe": data.get("universe") or [],
           "plan": data.get("plan") or [],
           "tests": data.get("tests") or [],
           "findings": data.get("findings") or [],
           "actions": data.get("actions") or [],
           "evidence": data.get("evidence") or []}
    for key, val in out.items():
        if key != "_label" and not isinstance(val, list):
            raise ValueError(f"{key} must be a list")
    for ev in out["evidence"]:
        bad = FORBIDDEN_EVIDENCE_KEYS & {str(k).lower() for k in ev}
        if bad:
            raise ValueError(
                f"evidence {ev.get('id')}: field(s) {sorted(bad)} refused - "
                "evidence is inventoried by reference/hash only, never "
                "by content or secret value")
    return out


def _parse_date(value, field, rid):
    try:
        return date.fromisoformat(str(value)[:10])
    except ValueError:
        raise ValueError(f"{rid}: {field} must be ISO date, "
                         f"got {value!r}") from None


def universe_summary(data):
    u = data["universe"]
    return {"entity_count": len(u),
            "by_risk_rating": dict(Counter(
                e.get("risk_rating") or "(missing)" for e in u)),
            "by_owner": dict(Counter(e.get("owner") or "(missing)"
                                     for e in u)),
            "missing_fields": {e.get("id"): [f for f in
                               ("id", "name", "owner", "risk_rating")
                               if not e.get(f)]
                               for e in u
                               if any(not e.get(f) for f in
                                      ("id", "name", "owner",
                                       "risk_rating"))},
            "entities": u}


def plan_coverage(data, as_of=None):
    today = _parse_date(as_of, "as_of", "-") if as_of else date.today()
    universe_ids = {e.get("id") for e in data["universe"] if e.get("id")}
    planned_ids, rows, overdue, unknown = set(), [], [], []
    for item in data["plan"]:
        eid = item.get("entity_id")
        if eid in universe_ids:
            planned_ids.add(eid)
        elif eid:
            unknown.append({"plan_id": item.get("id"), "entity_id": eid})
        due = item.get("scheduled_date")
        status = item.get("status")
        is_overdue = bool(due and status not in ("complete", "completed",
                                                 "cancelled")
                          and _parse_date(due, "scheduled_date",
                                          item.get("id")) < today)
        if is_overdue:
            overdue.append(item.get("id"))
        rows.append({"id": item.get("id"), "entity_id": eid,
                     "title": item.get("title"), "status": status,
                     "scheduled_date": due if due else
                     _unavailable("scheduled_date not supplied"),
                     "overdue": is_overdue})
    return {"as_of": today.isoformat(),
            "universe_count": len(universe_ids),
            "planned_entity_count": len(planned_ids),
            "coverage_pct": round(100 * len(planned_ids) /
                                  len(universe_ids), 2)
            if universe_ids else _unavailable("audit universe is empty"),
            "unplanned_entities": sorted(universe_ids - planned_ids),
            "plan_items_for_unknown_entities": unknown,
            "overdue_plan_items": overdue,
            "plan": rows}


def testing_checklist(data):
    """Checklist from auditor-supplied tests; results as recorded."""
    rows = []
    for t in data["tests"]:
        result = t.get("result")
        if result is not None and result not in ("pass", "fail",
                                                 "not_tested", "n/a"):
            raise ValueError(f"test {t.get('id')}: result must be "
                             "pass|fail|not_tested|n/a or null")
        rows.append({
            "id": t.get("id"), "control_id": t.get("control_id"),
            "entity_id": t.get("entity_id"),
            "procedure": t.get("procedure") or
            _unavailable("procedure not supplied; not invented here"),
            "sample_size": t.get("sample_size") if
            t.get("sample_size") is not None else
            _unavailable("sample_size not supplied"),
            "result": result if result is not None else
            _unavailable("result not recorded; control is NOT assumed "
                         "to pass"),
            "evidence_ids": list(t.get("evidence_ids") or [])})
    counts = Counter(r["result"] if isinstance(r["result"], str)
                     else "unavailable" for r in rows)
    return {"test_count": len(rows), "by_result": dict(counts),
            "failed_tests": [r["id"] for r in rows
                             if r["result"] == "fail"],
            "tests_without_evidence": [r["id"] for r in rows
                                       if not r["evidence_ids"]],
            "checklist": rows,
            "note": "Results are auditor-recorded. A pass here means the "
                    "record says pass, nothing more."}


def findings_register(data, as_of=None):
    today = _parse_date(as_of, "as_of", "-") if as_of else date.today()
    rows = []
    for f in data["findings"]:
        sev = f.get("severity")
        if sev is not None and sev not in SEVERITIES:
            raise ValueError(f"finding {f.get('id')}: severity must be "
                             f"one of {SEVERITIES} or null")
        raised = f.get("raised_date")
        age = (today - _parse_date(raised, "raised_date", f.get("id"))).days \
            if raised else _unavailable("raised_date not supplied")
        rows.append({"id": f.get("id"), "title": f.get("title"),
                     "entity_id": f.get("entity_id"),
                     "severity": sev if sev else
                     _unavailable("severity not supplied"),
                     "status": f.get("status"),
                     "raised_date": raised, "age_days": age,
                     "repeat": bool(f.get("repeat"))})
    return {"as_of": today.isoformat(), "finding_count": len(rows),
            "by_severity": dict(Counter(
                r["severity"] if isinstance(r["severity"], str)
                else "unavailable" for r in rows)),
            "by_status": dict(Counter(r["status"] or "(missing)"
                                      for r in rows)),
            "repeat_findings": [r["id"] for r in rows if r["repeat"]],
            "open_critical_high": [r["id"] for r in rows
                                   if r["severity"] in ("critical", "high")
                                   and r["status"] not in
                                   ("closed", "remediated")],
            "findings": rows}


def action_tracking(data, as_of=None):
    today = _parse_date(as_of, "as_of", "-") if as_of else date.today()
    rows, overdue = [], []
    for a in data["actions"]:
        due, status = a.get("due_date"), a.get("status")
        done = status in ("complete", "completed", "closed")
        if due:
            due_d = _parse_date(due, "due_date", a.get("id"))
            days = (due_d - today).days
            is_overdue = not done and due_d < today
        else:
            days, is_overdue = _unavailable("due_date not supplied; "
                                            "overdue cannot be assessed"), \
                False
        if is_overdue:
            overdue.append({"id": a.get("id"), "finding_id":
                            a.get("finding_id"), "owner": a.get("owner"),
                            "due_date": due, "days_overdue": -days})
        rows.append({"id": a.get("id"), "finding_id": a.get("finding_id"),
                     "action": a.get("action"), "owner": a.get("owner"),
                     "status": status, "due_date": due,
                     "days_until_due": days, "overdue": is_overdue})
    return {"as_of": today.isoformat(), "action_count": len(rows),
            "by_status": dict(Counter(r["status"] or "(missing)"
                                      for r in rows)),
            "by_owner": dict(Counter(r["owner"] or "(missing)"
                                     for r in rows)),
            "overdue_actions": sorted(overdue,
                                      key=lambda x: -x["days_overdue"]),
            "actions_without_due_date": [r["id"] for r in rows
                                         if not r["due_date"]],
            "actions": rows}


def evidence_inventory(data):
    rows = []
    for ev in data["evidence"]:
        h = ev.get("sha256")
        if h is None:
            hash_status = _unavailable("no sha256 supplied; integrity "
                                       "cannot be checked from here")
        elif SHA256_RE.match(str(h)):
            hash_status = {"value": "well-formed sha256 (not verified "
                           "against the file - file not accessed)",
                           "available": True}
        else:
            hash_status = {"value": "malformed sha256", "available": True}
        rows.append({"id": ev.get("id"), "reference": ev.get("reference")
                     or _unavailable("reference not supplied"),
                     "description": ev.get("description"),
                     "finding_id": ev.get("finding_id"),
                     "test_id": ev.get("test_id"),
                     "sha256": h, "hash_status": hash_status})
    referenced = {eid for t in data["tests"]
                  for eid in (t.get("evidence_ids") or [])}
    return {"evidence_count": len(rows), "evidence": rows,
            "evidence_not_linked_to_a_test": [r["id"] for r in rows
                                              if r["id"] not in referenced],
            "note": "References/hashes only. Evidence content is never "
                    "stored, read, or verified by this tool."}


def full_report(data, as_of=None):
    return {"independence_note": INDEPENDENCE_NOTE,
            "universe": universe_summary(data),
            "plan": plan_coverage(data, as_of=as_of),
            "checklist": testing_checklist(data),
            "findings": findings_register(data, as_of=as_of),
            "actions": action_tracking(data, as_of=as_of),
            "evidence": evidence_inventory(data)}


def render_markdown(data, as_of=None):
    r = full_report(data, as_of=as_of)
    lines = ["# Internal Audit Report (working summary)", ""]
    if data.get("_label"):
        lines += [f"> Data label: {data['_label']}", ""]
    lines += [f"> {INDEPENDENCE_NOTE}", "",
              f"Universe: {r['universe']['entity_count']} entities; "
              f"plan coverage: {r['plan']['coverage_pct']}; "
              f"unplanned: {r['plan']['unplanned_entities']}",
              f"Tests: {r['checklist']['by_result']} "
              f"(failed: {r['checklist']['failed_tests']})",
              f"Findings by severity: {r['findings']['by_severity']}; "
              f"open critical/high: {r['findings']['open_critical_high']}",
              "", "| Finding | Severity | Status | Age (days) |",
              "|---|---|---|---|"]
    for f in r["findings"]["findings"]:
        sev = f["severity"] if isinstance(f["severity"], str) \
            else "unavailable"
        age = f["age_days"] if isinstance(f["age_days"], int) \
            else "unavailable"
        lines.append(f"| {f['id']} {f['title'] or ''} | {sev} | "
                     f"{f['status']} | {age} |")
    lines += ["", "Overdue management actions:"]
    for a in r["actions"]["overdue_actions"]:
        lines.append(f"- {a['id']} (finding {a['finding_id']}, owner "
                     f"{a['owner']}) due {a['due_date']}, "
                     f"{a['days_overdue']}d overdue")
    if not r["actions"]["overdue_actions"]:
        lines.append("- none recorded as overdue")
    lines += ["", f"Evidence items (references/hashes only): "
              f"{r['evidence']['evidence_count']}", "",
              "This summary organises auditor-recorded data. It is not "
              "an audit opinion, assurance, or certification."]
    return "\n".join(lines) + "\n"
