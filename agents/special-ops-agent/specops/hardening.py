"""Hardening checklist runs.

Items are CIS-*style* (grouped, imperative, pass/fail/na) — this is NOT
an official CIS Benchmark, carries no CIS scoring, and must not be
represented as CIS compliance. Results are operator-attested; nothing
here probes a host.

Score % = pass / (pass + fail) * 100. `na` items are excluded from the
denominator and reported separately. An item is overdue when its
due_date is before `as_of` and its result is not pass/na.
"""
from __future__ import annotations

from collections import Counter
from datetime import date

from .io_utils import InputError, load_records, norm, parse_date

RESULTS = ("pass", "fail", "na")

# CIS-style template: defensive hygiene for Erik's own systems.
DEFAULT_CHECKLIST = [
    {"id": "H-01", "category": "identity", "title": "MFA enforced on all admin accounts"},
    {"id": "H-02", "category": "identity", "title": "Default/vendor accounts disabled or renamed"},
    {"id": "H-03", "category": "identity", "title": "Least-privilege roles reviewed this quarter"},
    {"id": "H-04", "category": "patching", "title": "OS and application patches applied within policy window"},
    {"id": "H-05", "category": "patching", "title": "End-of-life software removed or isolated"},
    {"id": "H-06", "category": "network", "title": "Unused ports/services disabled on internet-facing assets"},
    {"id": "H-07", "category": "network", "title": "Admin interfaces not reachable from the public internet"},
    {"id": "H-08", "category": "data", "title": "Backups run on schedule and a restore was tested"},
    {"id": "H-09", "category": "data", "title": "Encryption at rest enabled for sensitive data stores"},
    {"id": "H-10", "category": "logging", "title": "Auth and admin-action logs collected centrally"},
    {"id": "H-11", "category": "logging", "title": "Log retention meets policy and alerts are triaged"},
    {"id": "H-12", "category": "secrets", "title": "Secrets in a vault/env store, none committed to repos"},
]


def score_run(items: list[dict], as_of=None) -> dict:
    if not items:
        raise InputError("no checklist items supplied")
    as_of_date = parse_date(as_of, "as_of") if as_of else date.today()
    scored, overdue = [], []
    for item in items:
        result = norm(item.get("result"))
        if result not in RESULTS:
            raise InputError(
                f"checklist item {item.get('id') or item.get('title')!r}: "
                f"result must be pass|fail|na, got {item.get('result')!r}")
        due = item.get("due_date") or item.get("due")
        due_date = parse_date(due, "due_date") if due else None
        is_overdue = bool(due_date and due_date < as_of_date
                          and result not in ("pass", "na"))
        row = {
            "id": str(item.get("id") or ""),
            "title": str(item.get("title") or ""),
            "category": norm(item.get("category")) or "general",
            "result": result,
            "owner": str(item.get("owner") or "unassigned"),
            "due_date": due_date.isoformat() if due_date else None,
            "overdue": is_overdue,
            "days_overdue": (as_of_date - due_date).days if is_overdue else 0,
            "evidence": str(item.get("evidence") or ""),
        }
        scored.append(row)
        if is_overdue:
            overdue.append(row)
    counts = Counter(r["result"] for r in scored)
    denominator = counts["pass"] + counts["fail"]
    score_pct = round(100.0 * counts["pass"] / denominator, 2) \
        if denominator else None
    by_category = {}
    for cat in sorted({r["category"] for r in scored}):
        rows = [r for r in scored if r["category"] == cat]
        c = Counter(r["result"] for r in rows)
        d = c["pass"] + c["fail"]
        by_category[cat] = {
            "pass": c["pass"], "fail": c["fail"], "na": c["na"],
            "score_pct": round(100.0 * c["pass"] / d, 2) if d else None}
    return {
        "as_of": as_of_date.isoformat(),
        "item_count": len(scored),
        "pass": counts["pass"], "fail": counts["fail"], "na": counts["na"],
        "score_pct": score_pct,
        "score_math": (f"{counts['pass']} pass / ({counts['pass']} pass + "
                       f"{counts['fail']} fail) = {score_pct}% "
                       f"({counts['na']} na excluded)"),
        "overdue_count": len(overdue),
        "overdue": sorted(overdue, key=lambda r: -r["days_overdue"]),
        "failing": [r for r in scored if r["result"] == "fail"],
        "by_category": by_category,
        "items": scored,
        "note": "CIS-style checklist, not an official CIS Benchmark; "
                "results are operator-attested, nothing was probed.",
    }


def run_from_file(path, as_of=None) -> dict:
    records, synthetic = load_records(
        path, keys=("items", "checklist", "records", "data", "rows"))
    result = score_run(records, as_of=as_of)
    result["synthetic"] = synthetic
    if synthetic:
        result["data_label"] = "SYNTHETIC SAMPLE DATA - not a real run"
    return result
