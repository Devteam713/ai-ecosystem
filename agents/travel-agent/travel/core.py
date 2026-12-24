"""Travel planning math over user-supplied data only. No booking, no live
prices/rates: missing inputs are reported unavailable, never invented."""
from __future__ import annotations
import datetime as dt

def _d(s):
    return dt.date.fromisoformat(str(s))

def plan_trip(name, start, end, destinations, budget=None):
    s, e = _d(start), _d(end)
    if e < s: raise ValueError("end date is before start date")
    if not destinations: raise ValueError("at least one destination is required")
    days = (e - s).days + 1
    budget = budget or {}
    total = round(sum(float(v) for v in budget.values()), 2) if budget else None
    return {"trip": name, "start": str(s), "end": str(e), "days": days,
            "nights": days - 1, "destinations": list(destinations),
            "budget_by_category": {k: round(float(v), 2) for k, v in budget.items()},
            "budget_total": total if total is not None else
                {"value": None, "available": False, "reason": "no budget supplied"},
            "budget_per_day": round(total / days, 2) if total is not None else None,
            "booking": "none - planning only, nothing is booked"}

def budget_tracker(planned, expenses, days=None):
    """planned: {category: amount}; expenses: [{category, amount, ...}]"""
    spent = {}
    for x in expenses:
        spent[x["category"]] = spent.get(x["category"], 0.0) + float(x["amount"])
    cats = sorted(set(planned) | set(spent))
    rows = {c: {"planned": round(float(planned.get(c, 0)), 2),
                "spent": round(spent.get(c, 0.0), 2),
                "remaining": round(float(planned.get(c, 0)) - spent.get(c, 0.0), 2),
                "over_budget": spent.get(c, 0.0) > float(planned.get(c, 0))}
            for c in cats}
    tp, ts = sum(float(v) for v in planned.values()), sum(spent.values())
    return {"by_category": rows, "planned_total": round(tp, 2),
            "spent_total": round(ts, 2), "remaining_total": round(tp - ts, 2),
            "pct_spent": round(100 * ts / tp, 2) if tp else None,
            "spent_per_day": round(ts / days, 2) if days else
                {"value": None, "available": False, "reason": "trip days not supplied"},
            "over_budget_categories": [c for c in cats if rows[c]["over_budget"]]}

def _mins(t):
    h, m = str(t).split(":"); return int(h) * 60 + int(m)

def itinerary(items):
    """items: [{date, start 'HH:MM', end 'HH:MM', title}] supplied by user."""
    by_day, conflicts = {}, []
    for it in items:
        if _mins(it["end"]) <= _mins(it["start"]):
            conflicts.append({"type": "invalid_time_range", "item": it["title"],
                              "date": it["date"]})
        by_day.setdefault(it["date"], []).append(it)
    days = {}
    for date in sorted(by_day):
        day = sorted(by_day[date], key=lambda x: _mins(x["start"]))
        days[date] = day
        for a, b in zip(day, day[1:]):
            if _mins(b["start"]) < _mins(a["end"]):
                conflicts.append({"type": "overlap", "date": date,
                                  "items": [a["title"], b["title"]]})
    return {"days": days, "day_count": len(days), "item_count": len(items),
            "conflicts": conflicts, "has_conflicts": bool(conflicts)}

class PackingChecklist:
    def __init__(self, items=None):
        self.items = {i: False for i in (items or [])}
    def add(self, item): self.items.setdefault(item, False); return self.state()
    def check(self, item, packed=True):
        if item not in self.items: raise ValueError(f"unknown item: {item}")
        self.items[item] = bool(packed); return self.state()
    def state(self):
        packed = [i for i, v in self.items.items() if v]
        return {"items": dict(self.items), "packed": packed,
                "unpacked": [i for i, v in self.items.items() if not v],
                "progress_pct": round(100 * len(packed) / len(self.items), 2)
                                if self.items else None}

def packing_state(items, packed):
    cl = PackingChecklist(items)
    for p in packed: cl.check(p)
    return cl.state()

def convert_currency(amount, rate=None, from_currency="?", to_currency="?"):
    """Rate must be user-supplied; no live rate is fetched or claimed."""
    if rate is None:
        return {"value": None, "available": False,
                "reason": "no user-supplied exchange rate; live rates are not fetched"}
    if float(rate) <= 0: raise ValueError("rate must be positive")
    return {"amount": float(amount), "from": from_currency, "to": to_currency,
            "rate_used": float(rate), "rate_source": "user-supplied",
            "converted": round(float(amount) * float(rate), 2)}
