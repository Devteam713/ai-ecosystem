"""Policy acknowledgment tracking against active employees."""
from __future__ import annotations

from .directory import is_active
from .ingest import unavailable


def policies(data):
    pols = data.rows("policies")
    acks = data.rows("policy_acknowledgments")
    if pols is None:
        return unavailable("no 'policies' section in the supplied data")
    active = [e for e in data.employees() if is_active(e)]
    acked = {}
    for a in acks or []:
        acked.setdefault(a.get("policy_id"), set()).add(a.get("employee_id"))
    out = []
    for p in pols:
        pid = p.get("policy_id")
        done_ids = acked.get(pid, set())
        missing = [{"employee_id": e.get("employee_id"),
                    "name": e.get("name"),
                    "department": e.get("department")}
                   for e in active if e.get("employee_id") not in done_ids]
        ack_count = sum(1 for e in active
                        if e.get("employee_id") in done_ids)
        out.append({
            "policy_id": pid,
            "name": p.get("name"),
            "version": p.get("version"),
            "active_employees": len(active),
            "acknowledged": ack_count,
            "acknowledgment_pct": round(100 * ack_count / len(active), 1)
            if active else None,
            "missing_count": len(missing),
            "missing": missing,
        })
    result = {"available": True, "policies": out,
              "basis": "active employees in the supplied data"}
    if acks is None:
        result["acknowledgments"] = unavailable(
            "no 'policy_acknowledgments' section; everyone counts as "
            "not acknowledged in the table above")
    return result
