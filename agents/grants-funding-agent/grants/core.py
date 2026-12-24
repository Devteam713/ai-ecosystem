"""Grants/funding tracking over user-supplied opportunities and docs.
No auto-submit, no eligibility guarantee: scoring is checklist math only."""
from __future__ import annotations
import datetime as dt

STATUSES = ("researching", "eligible", "drafting", "submitted", "awarded",
            "declined", "passed")

def _d(s): return dt.date.fromisoformat(str(s))

def tracker_summary(opportunities):
    rows, issues, by_status = [], [], {}
    for o in opportunities:
        if not o.get("funder") or not o.get("deadline"):
            issues.append({"issue": "missing_funder_or_deadline", "opportunity": o})
            continue
        status = o.get("status", "researching")
        if status not in STATUSES:
            issues.append({"issue": f"unknown_status:{status}", "funder": o["funder"]})
        by_status[status] = by_status.get(status, 0) + 1
        rows.append({"funder": o["funder"], "program": o.get("program"),
                     "amount": float(o["amount"]) if o.get("amount") is not None else None,
                     "deadline": o["deadline"], "status": status})
    amounts = [r["amount"] for r in rows if r["amount"] is not None]
    return {"opportunity_count": len(rows), "by_status": by_status,
            "total_amount_tracked": round(sum(amounts), 2) if amounts else
                {"value": None, "available": False, "reason": "no amounts supplied"},
            "opportunities": sorted(rows, key=lambda r: r["deadline"]),
            "issues": issues}

def deadline_alerts(opportunities, today=None, warn_days=14):
    today = _d(today) if today else dt.date.today()
    alerts = []
    for o in opportunities:
        if not o.get("deadline"): continue
        if o.get("status") in ("submitted", "awarded", "declined", "passed"):
            continue
        days = (_d(o["deadline"]) - today).days
        level = ("overdue" if days < 0 else "due_soon" if days <= warn_days
                 else "upcoming")
        alerts.append({"funder": o.get("funder"), "program": o.get("program"),
                       "deadline": o["deadline"], "days_until": days,
                       "level": level, "status": o.get("status", "researching")})
    return {"today": str(today), "warn_days": warn_days,
            "alerts": sorted(alerts, key=lambda a: a["days_until"]),
            "overdue": sum(a["level"] == "overdue" for a in alerts),
            "due_soon": sum(a["level"] == "due_soon" for a in alerts)}

def eligibility_score(criteria):
    """criteria: [{name, met: true|false|null}] null = unknown, counts as gap."""
    if not criteria: raise ValueError("no criteria supplied")
    met = [c["name"] for c in criteria if c.get("met") is True]
    gaps = [{"name": c["name"],
             "state": "not_met" if c.get("met") is False else "unknown"}
            for c in criteria if c.get("met") is not True]
    return {"criteria": len(criteria), "met": met, "gaps": gaps,
            "pct_met": round(100 * len(met) / len(criteria), 2),
            "note": "checklist score only - not an eligibility determination; "
                    "the funder decides"}

def application_pack(required, present):
    """required/present: lists of document names the user supplies."""
    present_set = set(present)
    missing = [r for r in required if r not in present_set]
    extra = [p for p in present if p not in set(required)]
    return {"required": list(required), "present": [r for r in required
            if r in present_set], "missing": missing, "extra_files": extra,
            "completeness_pct": round(100 * (len(required) - len(missing))
                                      / len(required), 2) if required else None,
            "ready_to_submit": not missing and bool(required),
            "note": "assembly checklist only - nothing is submitted automatically"}

def submission_log(entries):
    """entries: [{funder, submitted_on, amount_requested?, confirmation?}]"""
    rows, issues = [], []
    for e in entries:
        if not e.get("funder") or not e.get("submitted_on"):
            issues.append({"issue": "missing_funder_or_date", "entry": e}); continue
        rows.append({"funder": e["funder"], "program": e.get("program"),
                     "submitted_on": e["submitted_on"],
                     "amount_requested": float(e["amount_requested"])
                         if e.get("amount_requested") is not None else None,
                     "confirmation": e.get("confirmation") or
                         {"value": None, "available": False,
                          "reason": "no confirmation reference recorded"}})
    amounts = [r["amount_requested"] for r in rows
               if r["amount_requested"] is not None]
    return {"submissions": sorted(rows, key=lambda r: r["submitted_on"]),
            "count": len(rows), "issues": issues,
            "total_requested": round(sum(amounts), 2) if amounts else None}
