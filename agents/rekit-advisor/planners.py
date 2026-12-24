"""Goal, debt, tax/retirement planners. Educational only — parameters are
user inputs; defaults are labeled assumptions, not tax law or advice."""
from __future__ import annotations
from datetime import date

def _months_until(target: str, today: date) -> float:
    y, m, d = (int(x) for x in target.split("-"))
    return max(0.0, ((date(y, m, d) - today).days) / 30.44)

def goal_progress(goal: dict, net_worth: float, cash: float, today=None) -> dict:
    today = today or date.today()
    target, saved = goal.get("target_amount"), float(goal.get("saved_amount") or 0)
    out = {"name": goal["name"], "target_amount": target, "saved_amount": saved,
           "target_date": goal.get("target_date"), "note": goal.get("note", "")}
    if not target:
        out.update(status="needs-target", pct=None, required_monthly=None,
                   flag="Target amount not set — Erik sets it (see note).")
        return out
    out["pct"] = round(100 * saved / target, 1)
    out["remaining"] = round(target - saved, 2)
    out["cash_covers_pct"] = round(100 * cash / target, 1) if target else None
    if goal.get("target_date"):
        months = _months_until(goal["target_date"], today)
        out["months_left"] = round(months, 1)
        out["required_monthly"] = round(out["remaining"] / months, 2) if months > 0 else out["remaining"]
        out["status"] = "funded" if saved >= target else ("behind" if months < 1 else "in-progress")
    else:
        out.update(months_left=None, required_monthly=None,
                   status="funded" if saved >= target else "no-date")
    return out

def _payoff(debts, extra_monthly, order_key):
    ds = [dict(d) for d in debts if d["balance"] > 0]
    ds.sort(key=order_key)
    months, interest = 0, 0.0
    while ds and months < 1200:
        months += 1
        budget = extra_monthly + sum(d.get("minimum") or 0 for d in ds)
        for d in ds:  # interest accrues monthly
            i = d["balance"] * ((d.get("apr") or 0) / 100) / 12
            d["balance"] += i; interest += i
        for d in ds:  # minimums first
            pay = min(d.get("minimum") or 0, d["balance"], budget)
            d["balance"] -= pay; budget -= pay
        for d in ds:  # extra to first in order
            if budget <= 0: break
            pay = min(d["balance"], budget); d["balance"] -= pay; budget -= pay
        ds = [d for d in ds if d["balance"] > 0.005]
        if budget <= 0 and all((d.get("minimum") or 0) <= 0 for d in ds):
            return {"months": None, "total_interest": round(interest, 2),
                    "flag": "No minimums/extra set — never pays off at this rate."}
    return {"months": months, "total_interest": round(interest, 2)}

def debt_plan(debts, extra_monthly=0.0) -> dict:
    """Avalanche (highest APR first) vs snowball (smallest balance first)."""
    norm = [{"name": d["name"], "balance": float(d["balance"]),
             "apr": d.get("apr"), "minimum": d.get("minimum")} for d in debts]
    return {
        "total_balance": round(sum(d["balance"] for d in norm), 2),
        "avalanche_order": [d["name"] for d in sorted(norm, key=lambda d: -(d["apr"] or 0))],
        "snowball_order": [d["name"] for d in sorted(norm, key=lambda d: d["balance"])],
        "avalanche": _payoff(norm, extra_monthly, lambda d: -(d["apr"] or 0)),
        "snowball": _payoff(norm, extra_monthly, lambda d: d["balance"]),
        "extra_monthly": extra_monthly,
        "disclaimer": "Educational comparison only, not financial advice. APRs/minimums are user/Plaid inputs.",
    }

def retirement_projection(current_balance, monthly_contribution, years,
                          assumed_return_pct=6.0, assumed_inflation_pct=2.5) -> dict:
    """Explicit assumptions in, sensitivity table out. Not advice."""
    def fv(r_pct):
        r = r_pct / 100 / 12; n = int(years * 12)
        bal = float(current_balance)
        for _ in range(n):
            bal = bal * (1 + r) + monthly_contribution
        return round(bal, 2)
    base = fv(assumed_return_pct)
    real = round(base / ((1 + assumed_inflation_pct / 100) ** years), 2)
    return {"assumptions": {"return_pct": assumed_return_pct,
                            "inflation_pct": assumed_inflation_pct,
                            "monthly_contribution": monthly_contribution,
                            "years": years, "current_balance": current_balance},
            "projected_nominal": base, "projected_today_dollars": real,
            "sensitivity": {f"{assumed_return_pct + d:+.1f}%": fv(assumed_return_pct + d)
                            for d in (-2, -1, 0, 1, 2)},
            "disclaimer": "Educational projection with assumed returns; markets vary. Not financial advice."}

def contribution_room(limit_input, contributed_ytd) -> dict:
    """Limit is a user input — this code asserts no tax-law figures."""
    if limit_input is None:
        return {"status": "needs-limit-input",
                "flag": "Enter this year's contribution limit for the account type; advisor asserts no tax figures."}
    return {"limit_input": limit_input, "contributed_ytd": contributed_ytd,
            "room_remaining": round(limit_input - contributed_ytd, 2)}
