"""Quarterly estimate from EXPLICIT user-supplied rate assumptions.
Labeled estimate everywhere. Not tax advice, not filing, no rates or
brackets are built in - without a user-supplied rate it is unavailable."""
from __future__ import annotations
from datetime import date

DISCLAIMER = ("ESTIMATE ONLY - arithmetic on the user-supplied rate "
              "assumption below. Not tax advice, not a filing position; "
              "verify with a qualified tax professional / official sources.")

def quarterly_estimate(income, deductions=0.0, rate_pct=None,
                       payments_made=0.0, quarters_remaining=4) -> dict:
    if income < 0 or deductions < 0 or payments_made < 0:
        raise ValueError("income/deductions/payments_made must be >= 0")
    if not 1 <= quarters_remaining <= 4:
        raise ValueError("quarters_remaining must be 1-4")
    taxable = max(income - deductions, 0.0)
    base = {"label": "estimate", "disclaimer": DISCLAIMER,
            "assumptions": {"income": income, "deductions": deductions,
                            "rate_pct_user_supplied": rate_pct,
                            "payments_made": payments_made,
                            "quarters_remaining": quarters_remaining},
            "taxable_base": round(taxable, 2)}
    if rate_pct is None:
        base["estimated_tax"] = {"value": None, "available": False,
            "reason": "no user-supplied rate_pct assumption; no rate is built in"}
        base["per_quarter_remaining"] = base["estimated_tax"]
        return base
    if not 0 <= rate_pct <= 100: raise ValueError("rate_pct must be 0-100")
    est = taxable * rate_pct / 100
    remaining = max(est - payments_made, 0.0)
    base.update({"estimated_tax": round(est, 2),
                 "remaining_after_payments": round(remaining, 2),
                 "per_quarter_remaining": round(remaining / quarters_remaining, 2)})
    return base

def checklist_state(items) -> dict:
    """items: [{name, status: done|pending|missing, note?}]"""
    valid = ("done", "pending", "missing")
    norm = []
    for it in items:
        status = str(it.get("status") or "missing").lower()
        if status not in valid:
            raise ValueError(f"status must be one of {valid}, got {status!r}")
        norm.append({"name": it.get("name", "unnamed"), "status": status,
                     "note": it.get("note")})
    done = [i for i in norm if i["status"] == "done"]
    return {"total": len(norm), "done": len(done),
            "pct_done": round(len(done)/len(norm)*100, 1) if norm else None,
            "pending": [i["name"] for i in norm if i["status"] == "pending"],
            "missing": [i["name"] for i in norm if i["status"] == "missing"],
            "items": norm}

def deadlines(year, user_dates=None, as_of=None) -> dict:
    """Standard US federal quarterly estimated-tax dates, labeled verify
    (weekend/holiday shifts and state dates NOT computed), merged with
    user-supplied dates [{name, date}]."""
    std = [(f"Q1 estimated tax {year}", date(year, 4, 15)),
           (f"Q2 estimated tax {year}", date(year, 6, 15)),
           (f"Q3 estimated tax {year}", date(year, 9, 15)),
           (f"Q4 estimated tax {year}", date(year + 1, 1, 15))]
    out = [{"name": n, "date": d.isoformat(), "source": "standard quarterly date - VERIFY"}
           for n, d in std]
    for u in user_dates or []:
        d = date.fromisoformat(u["date"])
        out.append({"name": u.get("name", "user date"), "date": d.isoformat(),
                    "source": "user-supplied"})
    ref = date.fromisoformat(as_of) if as_of else date.today()
    for e in out:
        e["days_until"] = (date.fromisoformat(e["date"]) - ref).days
    out.sort(key=lambda e: e["date"])
    return {"year": year, "as_of": ref.isoformat(), "deadlines": out,
            "note": "standard dates do not account for weekend/holiday shifts, "
                    "extensions or state deadlines - verify before relying"}
