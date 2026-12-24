"""Mortgage amortisation: fixed-rate, monthly payments, optional extra
principal. Arithmetic on user-supplied figures only."""
from __future__ import annotations

def _check(principal, annual_rate_pct, years):
    if principal <= 0: raise ValueError("principal must be > 0")
    if annual_rate_pct < 0: raise ValueError("annual_rate_pct must be >= 0")
    if years <= 0: raise ValueError("years must be > 0")

def monthly_payment(principal: float, annual_rate_pct: float, years: float) -> float:
    _check(principal, annual_rate_pct, years)
    n = round(years * 12); r = annual_rate_pct / 100 / 12
    if r == 0: return principal / n
    return principal * r / (1 - (1 + r) ** -n)

def amortisation_schedule(principal, annual_rate_pct, years,
                          extra_monthly=0.0, schedule_limit=None) -> dict:
    """Full schedule (optionally truncated for display; totals always full).
    Final payment is adjusted so the balance ends at exactly 0."""
    _check(principal, annual_rate_pct, years)
    if extra_monthly < 0: raise ValueError("extra_monthly must be >= 0")
    r = annual_rate_pct / 100 / 12
    base = monthly_payment(principal, annual_rate_pct, years)
    balance, month, rows, tot_int, tot_prin = float(principal), 0, [], 0.0, 0.0
    while balance > 0.005 and month < 1200:
        month += 1
        interest = balance * r
        principal_paid = min(balance, base - interest + extra_monthly)
        if principal_paid <= 0:
            raise ValueError("payment does not cover interest; check inputs")
        payment = interest + principal_paid
        balance -= principal_paid
        tot_int += interest; tot_prin += principal_paid
        rows.append({"month": month, "payment": round(payment, 2),
                     "principal": round(principal_paid, 2),
                     "interest": round(interest, 2),
                     "balance": round(max(balance, 0.0), 2)})
    yearly = []
    for i in range(0, len(rows), 12):
        chunk = rows[i:i+12]
        yearly.append({"year": i // 12 + 1,
                       "principal": round(sum(x["principal"] for x in chunk), 2),
                       "interest": round(sum(x["interest"] for x in chunk), 2),
                       "end_balance": chunk[-1]["balance"]})
    shown = rows if schedule_limit is None else rows[:schedule_limit]
    return {"principal": principal, "annual_rate_pct": annual_rate_pct,
            "term_years": years, "extra_monthly": extra_monthly,
            "monthly_payment": round(base, 2),
            "payoff_months": month, "payoff_years": round(month / 12, 2),
            "total_interest": round(tot_int, 2),
            "total_paid": round(tot_prin + tot_int, 2),
            "yearly_summary": yearly, "schedule": shown,
            "schedule_truncated": len(shown) < len(rows),
            "assumptions": "fixed rate, monthly payments, no taxes/insurance/fees in payment"}
