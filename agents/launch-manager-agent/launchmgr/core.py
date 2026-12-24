"""Launch management core: checklist runs, go/no-go gate, timeline,
risk/blocker register, approval-gated comms draft log. Pure functions
over plain dicts.

Invariants: missing input -> {"available": False, ...} / "unavailable",
never invented. This tool NEVER executes a launch and never sends comms:
launch_executed / dispatched_by_agent are always False. A go decision is
recorded only with a named human approver; the human launches outside
this tool.
"""
from __future__ import annotations

import json
import re
from datetime import date
from pathlib import Path

CHECK_STATUSES = ("pending", "in_progress", "done", "blocked", "waived")
MILESTONE_STATUSES = ("pending", "in_progress", "done", "missed")
RISK_KINDS = ("risk", "blocker")
SEVERITIES = ("low", "medium", "high", "critical")
RISK_STATUSES = ("open", "mitigating", "resolved", "accepted")
COMMS_STATUSES = ("draft", "pending_approval", "approved", "rejected")
GATE_DECISIONS = ("go", "no_go", "conditional_go")
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


class LaunchError(ValueError):
    pass


def empty_store() -> dict:
    return {"label": None, "launch": {"name": None, "launch_date": None},
            "checklist": [], "milestones": [], "risks": [], "comms": [],
            "checklist_runs": [], "gate_decisions": []}


def load_store(path) -> dict:
    p = Path(path)
    if not p.exists():
        raise LaunchError(f"store not found: {path} (create one with `add`, "
                          "or run `demo` for the synthetic sample)")
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
    except json.JSONDecodeError as e:
        raise LaunchError(f"invalid JSON in {path}: {e}") from e
    if not isinstance(data, dict):
        raise LaunchError("store must be a JSON object")
    store = empty_store()
    store.update({k: data.get(k, v) for k, v in store.items()})
    if not isinstance(store["launch"], dict):
        raise LaunchError("launch must be an object")
    for key in ("checklist", "milestones", "risks", "comms",
                "checklist_runs", "gate_decisions"):
        if not isinstance(store[key], list):
            raise LaunchError(f"{key} must be a list")
    return store


def save_store(path, store: dict) -> None:
    Path(path).write_text(json.dumps(store, indent=2) + "\n", encoding="utf-8")


def _next_id(items, prefix):
    nums = [int(m.group(1)) for it in items
            if (m := re.match(rf"^{prefix}-(\d+)$", str(it.get("id", ""))))]
    return f"{prefix}-{(max(nums) + 1) if nums else 1}"


def _require(value, name):
    if value is None or (isinstance(value, str) and not value.strip()):
        raise LaunchError(f"{name} is required")
    return value


def _check_date(value, name):
    if value is not None:
        if not DATE_RE.match(str(value)):
            raise LaunchError(f"{name} must look like YYYY-MM-DD, got {value!r}")
        try:
            date.fromisoformat(value)
        except ValueError:
            raise LaunchError(f"{name} is not a real date: {value!r}")
    return value


def _add(store, key, prefix, item):
    if any(i["id"] == item["id"] for i in store[key]):
        raise LaunchError(f"duplicate id {item['id']}")
    store[key].append(item)
    return item


def add_checklist_item(store, title, category="general", status="pending",
                       owner=None, required=True, due=None, item_id=None):
    _require(title, "title")
    if status not in CHECK_STATUSES:
        raise LaunchError(f"status must be one of {CHECK_STATUSES}")
    _check_date(due, "due")
    return _add(store, "checklist", "CHK",
                {"id": item_id or _next_id(store["checklist"], "CHK"),
                 "title": title, "category": category, "status": status,
                 "owner": owner, "required": bool(required), "due": due})


def add_milestone(store, title, milestone_date=None, status="pending",
                  owner=None, item_id=None):
    _require(title, "title")
    if status not in MILESTONE_STATUSES:
        raise LaunchError(f"status must be one of {MILESTONE_STATUSES}")
    _check_date(milestone_date, "date")
    return _add(store, "milestones", "MS",
                {"id": item_id or _next_id(store["milestones"], "MS"),
                 "title": title, "date": milestone_date, "status": status,
                 "owner": owner})


def add_risk(store, title, kind="risk", severity="medium", status="open",
             owner=None, mitigation=None, item_id=None):
    _require(title, "title")
    if kind not in RISK_KINDS:
        raise LaunchError(f"kind must be one of {RISK_KINDS}")
    if severity not in SEVERITIES:
        raise LaunchError(f"severity must be one of {SEVERITIES}")
    if status not in RISK_STATUSES:
        raise LaunchError(f"status must be one of {RISK_STATUSES}")
    return _add(store, "risks", "RISK",
                {"id": item_id or _next_id(store["risks"], "RISK"),
                 "title": title, "kind": kind, "severity": severity,
                 "status": status, "owner": owner, "mitigation": mitigation})


def add_comms(store, title, channel, audience=None, body=None,
              status="draft", item_id=None):
    """Comms are drafts only. 'approved'/'sent' cannot be set at add time;
    approval needs a named approver via approve_comms, and this tool
    never dispatches anything."""
    _require(title, "title"); _require(channel, "channel")
    if status not in ("draft", "pending_approval"):
        raise LaunchError(
            "new comms must start as draft or pending_approval; approval "
            "requires approve_comms with a named approver, and sending is "
            "done by a human outside this tool")
    return _add(store, "comms", "COM",
                {"id": item_id or _next_id(store["comms"], "COM"),
                 "title": title, "channel": channel, "audience": audience,
                 "body": body, "status": status, "approved_by": None,
                 "dispatched_by_agent": False})


def approve_comms(store, comms_id, approver, decision="approved"):
    _require(approver, "approver (named human)")
    if decision not in ("approved", "rejected"):
        raise LaunchError("decision must be approved or rejected")
    for c in store["comms"]:
        if c["id"] == comms_id:
            if c["status"] == "approved":
                raise LaunchError(f"{comms_id} is already approved")
            c["status"] = decision
            c["approved_by"] = approver if decision == "approved" else None
            c["decided_by"] = approver
            c["dispatched_by_agent"] = False
            return c
    raise LaunchError(f"comms id {comms_id} not in store")


def run_checklist(store, as_of=None, record=False) -> dict:
    """One checklist run: completion + failing required items."""
    _check_date(as_of, "as_of")
    items = store["checklist"]
    by_status = {s: 0 for s in CHECK_STATUSES}
    for i in items:
        by_status[i.get("status", "pending")] = \
            by_status.get(i.get("status", "pending"), 0) + 1
    required = [i for i in items if i.get("required")]
    req_done = [i for i in required if i.get("status") in ("done", "waived")]
    failing = [{"id": i["id"], "title": i["title"], "status": i["status"],
                "owner": i.get("owner"), "due": i.get("due")}
               for i in required if i.get("status") not in ("done", "waived")]
    run = {"as_of": as_of, "items": len(items), "by_status": by_status,
           "required_items": len(required), "required_complete": len(req_done),
           "required_completion_pct": (
               round(len(req_done) / len(required) * 100, 2)
               if required else None),
           "available": bool(required),
           "reason": None if required else
           "no required checklist items recorded — completion unavailable",
           "failing_required": failing,
           "passed": bool(required) and not failing}
    if record:
        run = {"id": _next_id(store["checklist_runs"], "RUN"), **run}
        store["checklist_runs"].append(run)
    return run


def timeline(store, as_of=None) -> dict:
    _check_date(as_of, "as_of")
    launch_date = store["launch"].get("launch_date")
    _check_date(launch_date, "launch_date")
    ms = sorted(store["milestones"],
                key=lambda m: (m.get("date") is None, m.get("date") or ""))
    days = None
    reason = None
    if launch_date and as_of:
        days = (date.fromisoformat(launch_date)
                - date.fromisoformat(as_of)).days
    else:
        reason = ("launch_date and/or as_of missing — days to launch "
                  "unavailable")
    return {"launch_name": store["launch"].get("name"),
            "launch_date": launch_date, "as_of": as_of,
            "days_to_launch": days, "available": days is not None,
            "reason": reason,
            "milestones": ms,
            "missed": [m["id"] for m in ms if m.get("status") == "missed"],
            "undated": [m["id"] for m in ms if not m.get("date")]}


def risk_register(store) -> dict:
    open_items = [r for r in store["risks"]
                  if r.get("status") in ("open", "mitigating")]
    return {"total": len(store["risks"]), "open": len(open_items),
            "open_blockers": [r for r in open_items
                              if r.get("kind") == "blocker"],
            "open_by_severity": {s: sum(1 for r in open_items
                                        if r.get("severity") == s)
                                 for s in SEVERITIES},
            "items": store["risks"]}


def go_no_go(store, as_of=None) -> dict:
    """Gate evaluation. Recommendation only — launch_executed is always
    False; a human approver records the decision and launches elsewhere."""
    run = run_checklist(store, as_of=as_of)
    reg = risk_register(store)
    hard, soft = [], []
    for f in run["failing_required"]:
        hard.append(f"required checklist item {f['id']} '{f['title']}' "
                    f"is {f['status']}")
    if not run["available"]:
        hard.append("no required checklist items recorded — cannot verify "
                    "launch readiness")
    for r in reg["open_blockers"]:
        if r["severity"] == "critical":
            hard.append(f"critical blocker {r['id']} '{r['title']}' is "
                        f"{r['status']}")
        elif r["severity"] == "high":
            soft.append(f"high blocker {r['id']} '{r['title']}' is "
                        f"{r['status']}")
    for r in store["risks"]:
        if (r.get("kind") == "risk" and r.get("severity") == "critical"
                and r.get("status") in ("open", "mitigating")):
            soft.append(f"critical risk {r['id']} '{r['title']}' is "
                        f"{r['status']}")
    pending_comms = [c["id"] for c in store["comms"]
                     if c.get("status") == "pending_approval"]
    if pending_comms:
        soft.append(f"comms awaiting approval: {', '.join(pending_comms)}")
    missed = timeline(store, as_of=as_of)["missed"]
    if missed:
        soft.append(f"missed milestones: {', '.join(missed)}")
    recommendation = ("no_go" if hard else
                      "conditional_go" if soft else "go")
    return {"recommendation": recommendation,
            "hard_blockers": hard, "conditions": soft,
            "checklist_run": run,
            "requires_named_approver": True,
            "launch_executed": False,
            "note": "recommendation only; a named human approver records "
                    "the decision and executes any launch outside this tool"}


def record_gate_decision(store, decision, approver, rationale=None,
                         as_of=None) -> dict:
    _require(approver, "approver (named human)")
    if decision not in GATE_DECISIONS:
        raise LaunchError(f"decision must be one of {GATE_DECISIONS}")
    gate = go_no_go(store, as_of=as_of)
    if decision == "go" and gate["hard_blockers"] and not rationale:
        raise LaunchError(
            "recording 'go' against hard blockers requires a rationale "
            "naming why the approver overrides them")
    rec = {"id": _next_id(store["gate_decisions"], "GATE"),
           "decision": decision, "approver": approver,
           "rationale": rationale, "as_of": as_of,
           "recommendation_at_decision": gate["recommendation"],
           "hard_blockers_at_decision": gate["hard_blockers"],
           "launch_executed": False}
    store["gate_decisions"].append(rec)
    return rec
