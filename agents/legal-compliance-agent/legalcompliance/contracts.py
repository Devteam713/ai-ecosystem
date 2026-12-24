"""Contract register: parties, dates, renewal/expiry alerts.

Status is derived only from dates/status the user supplied. A contract
with no end/renewal date gets no alert and is flagged missing_dates --
its expiry is unavailable, not assumed perpetual.
"""
from __future__ import annotations

from datetime import date, timedelta

from .ingest import Register, parse_date, rows, unavailable

CLOSED = {"terminated", "expired", "closed", "cancelled", "canceled"}


def _contract_view(c: dict, as_of: date, window_days: int) -> dict:
    start, end = parse_date(c.get("start_date")), parse_date(c.get("end_date"))
    renewal = parse_date(c.get("renewal_date")) or end
    parties = c.get("parties") if isinstance(c.get("parties"), list) else []
    status = str(c.get("status") or "").strip().lower() or None
    missing = [f for f, v in (("title", c.get("title")), ("parties", parties),
                              ("start_date", start), ("end_date", end))
               if not v]
    notice_deadline = None
    if renewal and isinstance(c.get("notice_days"), (int, float)):
        notice_deadline = renewal - timedelta(days=int(c["notice_days"]))
    if status in CLOSED:
        state = status
    elif end and end < as_of:
        state = "expired"
    elif start and start > as_of:
        state = "not_yet_started"
    elif end or renewal:
        state = "active"
    else:
        state = "unknown_dates"
    alerts = []
    if state == "active":
        if renewal and as_of <= renewal <= as_of + timedelta(days=window_days):
            alerts.append("renewal_or_expiry_within_window")
        if notice_deadline and as_of <= notice_deadline <= \
                as_of + timedelta(days=window_days):
            alerts.append("notice_deadline_within_window")
        if notice_deadline and notice_deadline < as_of <= (renewal or as_of):
            alerts.append("notice_deadline_passed")
    return {
        "id": c.get("id"), "title": c.get("title"),
        "parties": parties, "status_supplied": status, "state": state,
        "start_date": start.isoformat() if start else None,
        "end_date": end.isoformat() if end else None,
        "renewal_date": renewal.isoformat() if renewal else None,
        "days_to_renewal_or_expiry": (renewal - as_of).days if renewal else None,
        "notice_deadline": notice_deadline.isoformat() if notice_deadline else None,
        "notice_deadline_available": notice_deadline is not None,
        "value": c.get("value") if isinstance(c.get("value"), (int, float)) else None,
        "missing_fields": missing, "alerts": alerts,
    }


def contract_register(reg: Register, as_of: date, window_days: int = 90) -> dict:
    if reg.section("contracts") is None:
        return {"available": False, **unavailable(
            "no 'contracts' section in register")}
    views = [_contract_view(c, as_of, window_days)
             for c in rows(reg, "contracts")]
    by_state: dict[str, int] = {}
    for v in views:
        by_state[v["state"]] = by_state.get(v["state"], 0) + 1
    alerts = [v for v in views if v["alerts"]]
    alerts.sort(key=lambda v: v["days_to_renewal_or_expiry"]
                if v["days_to_renewal_or_expiry"] is not None else 10**9)
    values = [v["value"] for v in views if v["value"] is not None]
    return {
        "available": True, "as_of": as_of.isoformat(),
        "window_days": window_days, "total": len(views),
        "by_state": by_state,
        "alerts": alerts, "alert_count": len(alerts),
        "expired": [v for v in views if v["state"] == "expired"],
        "missing_dates_count": sum(1 for v in views
                                   if "end_date" in v["missing_fields"]),
        "total_value": ({"value": round(sum(values), 2), "available": True,
                         "basis": f"{len(values)} of {len(views)} contracts "
                                  "carry a numeric value; currency as supplied, "
                                  "not converted"}
                        if values else unavailable(
                            "no contract carries a numeric 'value'")),
        "contracts": views,
        "note": "Alerts are date arithmetic on supplied dates only; whether "
                "a contract auto-renews or can be terminated is a legal "
                "question this tool does not answer.",
    }
