"""Deployment checklist gate. Evaluates supplied checklist records:
a deployment is gate-ready only when every checklist item is true AND
a named approver is present. This tool never deploys anything - the
gate verdict is the product; execution stays with Erik/his systems.
"""
from __future__ import annotations

from .registry import unavailable

# Items a serious gate usually wants; absence is reported, not assumed.
EXPECTED_ITEMS = ("tests_passed", "eval_reviewed", "rollback_plan",
                  "monitoring_ready", "data_checks_passed")


def _evaluate(rec: dict) -> dict:
    checklist = rec.get("checklist")
    checklist = checklist if isinstance(checklist, dict) else {}
    items = {str(k): (v if isinstance(v, bool) else None)
             for k, v in checklist.items()}
    failing = sorted(k for k, v in items.items() if v is not True)
    missing_expected = sorted(i for i in EXPECTED_ITEMS
                              if i not in items)
    approver = rec.get("approver")
    approver = approver.strip() if isinstance(approver, str) \
        and approver.strip() else None
    blockers = []
    if not items:
        blockers.append("no checklist items recorded")
    if failing:
        blockers.append("checklist items not true: " + ", ".join(failing))
    if approver is None:
        blockers.append("no named approver")
    return {
        "model": rec.get("model"),
        "version": rec.get("version"),
        "environment": rec.get("environment"),
        "checklist": items,
        "failing_items": failing,
        "expected_items_missing": missing_expected,
        "approver": approver,
        "approved_at": rec.get("approved_at"),
        "gate_ready": not blockers,
        "blockers": blockers,
        "deploy_executed": False,
    }


def deployment_gate(reg, model: str | None = None) -> dict:
    if not reg.deployments:
        return unavailable("no 'deployments' section records in registry")
    recs = reg.deployments
    if model:
        recs = [d for d in recs if d.get("model") == model]
        if not recs:
            return unavailable(f"no deployment records for model "
                               f"'{model}'")
    rows = [_evaluate(r) for r in recs]
    return {
        "available": True,
        "model_filter": model,
        "count": len(rows),
        "gate_ready_count": sum(1 for r in rows if r["gate_ready"]),
        "blocked_count": sum(1 for r in rows if not r["gate_ready"]),
        "deployments": rows,
        "note": "gate evaluation only - no deployment was executed, "
                "and gate_ready is not an instruction to deploy; a "
                "named human approver is required and the deploy "
                "itself is Erik's/his system's step",
    }
