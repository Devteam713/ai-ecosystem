"""PTO balances, requests and conflicts. Planning math only: this does
not approve leave or interpret any leave policy/law."""
from __future__ import annotations

from datetime import date, timedelta

from .directory import is_active
from .ingest import parse_date, parse_number, unavailable


def business_days(start: date, end: date) -> int:
    """Inclusive Mon-Fri count; holidays are NOT known, so not subtracted."""
    if end < start:
        return 0
    days, cur = 0, start
    while cur <= end:
        if cur.weekday() < 5:
            days += 1
        cur += timedelta(days=1)
    return days


def _request_days(req):
    explicit = parse_number(req.get("days"))
    if explicit is not None:
        return explicit, "explicit 'days' field"
    start, end = parse_date(req.get("start_date")), parse_date(req.get("end_date"))
    if start and end:
        return float(business_days(start, end)), \
            "computed Mon-Fri inclusive (holidays unknown, not subtracted)"
    return None, "no days field and incomplete dates"


def _overlaps(a, b):
    a_s, a_e = parse_date(a.get("start_date")), parse_date(a.get("end_date"))
    b_s, b_e = parse_date(b.get("start_date")), parse_date(b.get("end_date"))
    if None in (a_s, a_e, b_s, b_e):
        return False
    return a_s <= b_e and b_s <= a_e


def pto(data, as_of: date):
    emps = data.employees()
    active = [e for e in emps if is_active(e)]
    with_balance = [e for e in active
                    if e.get("pto_balance_days") is not None]
    balances = {
        "available": bool(with_balance),
        "employees_with_balance": len(with_balance),
        "employees_missing_balance": len(active) - len(with_balance),
        "total_balance_days": round(sum(e["pto_balance_days"]
                                        for e in with_balance), 2)
        if with_balance else None,
        "avg_balance_days": round(sum(e["pto_balance_days"]
                                      for e in with_balance)
                                  / len(with_balance), 2)
        if with_balance else None,
        "low_balance": [{"employee_id": e.get("employee_id"),
                         "name": e.get("name"),
                         "department": e.get("department"),
                         "pto_balance_days": e["pto_balance_days"]}
                        for e in sorted(with_balance,
                                        key=lambda e: e["pto_balance_days"])
                        if e["pto_balance_days"] < 2],
    }
    if not with_balance:
        balances["reason"] = ("no pto_balance_days field on active "
                              "employees; balances are not estimated "
                              "from accrual rules (none supplied)")
    requests = data.rows("pto_requests")
    if requests is None:
        return {"available": True, "as_of": as_of.isoformat(),
                "balances": balances,
                "requests": unavailable("no 'pto_requests' section in "
                                        "the supplied data")}
    emp_map = data.employee_map()
    enriched = []
    for r in requests:
        days, basis = _request_days(r)
        emp = emp_map.get(r.get("employee_id")) or {}
        enriched.append({
            "request_id": r.get("request_id"),
            "employee_id": r.get("employee_id"),
            "name": emp.get("name"),
            "department": emp.get("department"),
            "start_date": r.get("start_date"),
            "end_date": r.get("end_date"),
            "days": days, "days_basis": basis,
            "status": r.get("status") or "unknown",
            "type": r.get("type"),
        })
    by_status = {}
    for r in enriched:
        by_status[r["status"]] = by_status.get(r["status"], 0) + 1
    pending = [r for r in enriched if r["status"] == "pending"]
    upcoming_approved = [r for r in enriched if r["status"] == "approved"
                         and (parse_date(r["end_date"]) or as_of) >= as_of]
    # Conflicts: overlapping approved/pending requests within a department,
    # same-employee overlaps, and requests exceeding known balance.
    live = [r for r in enriched if r["status"] in ("approved", "pending")]
    conflicts = []
    for i, a in enumerate(live):
        for b in live[i + 1:]:
            if not _overlaps(a, b):
                continue
            if a["employee_id"] == b["employee_id"]:
                kind = "same_employee_overlap"
            elif a["department"] and a["department"] == b["department"]:
                kind = "same_department_overlap"
            else:
                continue
            conflicts.append({"kind": kind,
                              "department": a["department"],
                              "requests": [a["request_id"], b["request_id"]],
                              "employees": [a["employee_id"],
                                            b["employee_id"]],
                              "window": [max(a["start_date"] or "",
                                             b["start_date"] or ""),
                                         min(a["end_date"] or "",
                                             b["end_date"] or "")]})
    over_balance = []
    for r in live:
        emp = emp_map.get(r["employee_id"]) or {}
        bal = emp.get("pto_balance_days")
        if bal is not None and r["days"] is not None and r["days"] > bal:
            over_balance.append({"request_id": r["request_id"],
                                 "employee_id": r["employee_id"],
                                 "name": r["name"], "days_requested": r["days"],
                                 "pto_balance_days": bal})
    return {
        "available": True,
        "as_of": as_of.isoformat(),
        "balances": balances,
        "requests": {
            "available": True,
            "total": len(enriched),
            "by_status": by_status,
            "pending": pending,
            "upcoming_approved": sorted(
                upcoming_approved, key=lambda r: r["start_date"] or ""),
            "conflicts": conflicts,
            "conflict_note": "overlap flag for planning only; whether "
                             "simultaneous leave is a problem depends on "
                             "coverage rules not supplied here",
            "exceeds_known_balance": over_balance,
        },
    }
