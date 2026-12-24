"""Data freshness SLA checks: supplied last_updated vs supplied
sla_hours, evaluated at an explicit clock (--now, else the register's
as_of, else current UTC - the basis is always stated). A dataset with
no last_updated or no SLA is unavailable, never assumed fresh."""
from __future__ import annotations

from datetime import datetime, timezone

from .registry import parse_ts, unavailable


def freshness_check(reg, now: datetime | None = None) -> dict:
    if not reg.freshness:
        return unavailable("no 'freshness' section records in register")
    if now is not None:
        clock, basis = now, "supplied --now"
    elif reg.as_of is not None:
        clock, basis = reg.as_of, "register as_of"
    else:
        clock, basis = datetime.now(timezone.utc), "current UTC time"
    rows, breaches, unknown = [], [], []
    for rec in reg.freshness:
        dataset = rec.get("dataset")
        updated = parse_ts(rec.get("last_updated"))
        sla = rec.get("sla_hours")
        sla = float(sla) if isinstance(sla, (int, float)) \
            and not isinstance(sla, bool) else None
        if updated is None or sla is None:
            reason = ("missing/unparseable last_updated" if updated is None
                      else "missing sla_hours")
            rows.append({"dataset": dataset, "status": "unavailable",
                         "reason": reason,
                         "last_updated": rec.get("last_updated"),
                         "sla_hours": sla, "age_hours": None})
            unknown.append(dataset)
            continue
        age_h = round((clock - updated).total_seconds() / 3600.0, 2)
        breached = age_h > sla
        rows.append({
            "dataset": dataset,
            "status": "breach" if breached else "within_sla",
            "last_updated": updated.isoformat(),
            "sla_hours": sla,
            "age_hours": age_h,
            "over_by_hours": round(age_h - sla, 2) if breached else 0.0,
            "future_timestamp": age_h < 0,
        })
        if breached:
            breaches.append(dataset)
    return {
        "available": True,
        "evaluated_at": clock.isoformat(),
        "clock_basis": basis,
        "datasets": rows,
        "breaches": breaches,
        "breach_count": len(breaches),
        "unavailable_count": len(unknown),
        "note": "last_updated values are as supplied in the register; "
                "no source system was polled",
    }
