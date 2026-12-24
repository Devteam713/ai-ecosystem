"""Experiment log over supplied records."""
from __future__ import annotations

from .registry import unavailable


def experiment_log(reg, status: str | None = None) -> dict:
    if not reg.experiments:
        return unavailable("no 'experiments' section records in registry")
    recs = reg.experiments
    if status:
        recs = [e for e in recs
                if str(e.get("status") or "").lower() == status.lower()]
        if not recs:
            return unavailable(f"no experiments with status '{status}'")
    rows, incomplete = [], []
    by_status: dict[str, int] = {}
    for e in recs:
        missing = [f for f in ("id", "hypothesis", "status")
                   if not e.get(f)]
        if missing:
            incomplete.append({"id": e.get("id"),
                               "missing_fields": missing})
        st = str(e.get("status") or "(unspecified)")
        by_status[st] = by_status.get(st, 0) + 1
        rows.append({
            "id": e.get("id"), "name": e.get("name"),
            "hypothesis": e.get("hypothesis"), "status": e.get("status"),
            "model_ref": e.get("model_ref"), "result": e.get("result"),
            "at": e.get("at"),
            "has_result": bool(e.get("result")),
        })
    return {
        "available": True,
        "status_filter": status,
        "count": len(rows),
        "by_status": dict(sorted(by_status.items())),
        "without_result": [r["id"] for r in rows if not r["has_result"]],
        "experiments": rows,
        "incomplete_records": incomplete,
        "note": "log of supplied records; no experiment was run here",
    }
