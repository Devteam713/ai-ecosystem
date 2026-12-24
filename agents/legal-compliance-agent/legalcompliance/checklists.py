"""Compliance checklist runs: completion and pass rates from supplied
item statuses (pass|fail|na|pending). A run with no items, or no
pass/fail items, reports its rate unavailable -- a checklist score is
bookkeeping, not a finding that anything is legally compliant."""
from __future__ import annotations

from .ingest import Register, parse_date, rows, unavailable

STATUSES = ("pass", "fail", "na", "pending")


def _run_view(run: dict) -> dict:
    items = run.get("items") if isinstance(run.get("items"), list) else []
    counts = {s: 0 for s in STATUSES}
    unknown = []
    failed = []
    for item in items:
        if not isinstance(item, dict):
            unknown.append(str(item))
            continue
        status = str(item.get("status") or "pending").strip().lower()
        if status in ("n/a", "not_applicable"):
            status = "na"
        if status not in counts:
            unknown.append(status)
            status = "pending"
        counts[status] += 1
        if status == "fail":
            failed.append(item.get("label"))
    total = sum(counts.values())
    decided = counts["pass"] + counts["fail"]
    run_date = parse_date(run.get("run_date"))
    return {
        "id": run.get("id"), "title": run.get("title"),
        "owner": run.get("owner"),
        "run_date": run_date.isoformat() if run_date else None,
        "items_total": total, "counts": counts,
        "unknown_statuses": unknown, "failed_items": failed,
        "completion_pct": (round((total - counts["pending"]) / total * 100, 2)
                           if total else None),
        "pass_rate_pct": ({"value": round(counts["pass"] / decided * 100, 2),
                           "available": True,
                           "basis": "pass / (pass + fail); na and pending "
                                    "excluded"}
                          if decided else unavailable(
                              "no pass/fail items in this run")),
    }


def checklist_runs(reg: Register) -> dict:
    if reg.section("checklists") is None:
        return {"available": False, **unavailable(
            "no 'checklists' section in register")}
    views = [_run_view(r) for r in rows(reg, "checklists")]
    totals = {s: sum(v["counts"][s] for v in views) for s in STATUSES}
    decided = totals["pass"] + totals["fail"]
    return {
        "available": True, "runs": len(views), "item_totals": totals,
        "overall_pass_rate_pct": (
            {"value": round(totals["pass"] / decided * 100, 2),
             "available": True, "basis": "all runs, pass / (pass + fail)"}
            if decided else unavailable("no pass/fail items in any run")),
        "runs_with_failures": [v["id"] for v in views if v["counts"]["fail"]],
        "incomplete_runs": [v["id"] for v in views if v["counts"]["pending"]],
        "checklists": views,
        "note": "Pass/fail is whatever the run recorded; this tool does not "
                "verify the underlying compliance.",
    }
