"""Rent-vs-buy, rental-return metrics, down-payment savings, weighted
property scoring. Every assumption is an explicit input, echoed back.
Missing inputs -> unavailable with reason, never invented."""
from __future__ import annotations
import math
from datetime import date
from .mortgage import amortisation_schedule, monthly_payment

def _unavail(reason): return {"value": None, "available": False, "reason": reason}

def rent_vs_buy(price, down_payment, annual_rate_pct, mortgage_years,
                horizon_years, monthly_rent, rent_growth_pct=0.0,
                appreciation_pct=0.0, property_tax_pct=0.0,
                insurance_annual=0.0, maintenance_pct=0.0,
                closing_cost_pct=0.0, selling_cost_pct=0.0) -> dict:
    if price <= 0 or monthly_rent < 0 or horizon_years <= 0:
        raise ValueError("price and horizon_years must be > 0, rent >= 0")
    if not 0 <= down_payment <= price:
        raise ValueError("down_payment must be between 0 and price")
    loan = price - down_payment
    sched = amortisation_schedule(loan, annual_rate_pct, mortgage_years) if loan else None
    months = round(horizon_years * 12)
    rent_total = sum(monthly_rent * (1 + rent_growth_pct/100) ** (m // 12)
                     for m in range(months))
    rows = sched["schedule"][:months] if sched else []
    mortgage_paid = sum(r["payment"] for r in rows)
    balance = rows[-1]["balance"] if rows else 0.0
    if sched and months >= len(sched["schedule"]): balance = 0.0
    home_value = price * (1 + appreciation_pct/100) ** horizon_years
    carrying = horizon_years * (price * property_tax_pct/100 + insurance_annual
                                + price * maintenance_pct/100)
    closing = price * closing_cost_pct/100
    net_sale = home_value * (1 - selling_cost_pct/100) - balance
    buy_net_cost = down_payment + closing + mortgage_paid + carrying - net_sale
    return {"assumptions": {"price": price, "down_payment": down_payment,
            "annual_rate_pct": annual_rate_pct, "mortgage_years": mortgage_years,
            "horizon_years": horizon_years, "monthly_rent": monthly_rent,
            "rent_growth_pct": rent_growth_pct, "appreciation_pct": appreciation_pct,
            "property_tax_pct": property_tax_pct, "insurance_annual": insurance_annual,
            "maintenance_pct": maintenance_pct, "closing_cost_pct": closing_cost_pct,
            "selling_cost_pct": selling_cost_pct,
            "note": "carrying costs held flat on purchase price; no tax-benefit, "
                    "opportunity-cost or PMI modelling"},
            "rent_total_cost": round(rent_total, 2),
            "buy_net_cost": round(buy_net_cost, 2),
            "difference_buy_minus_rent": round(buy_net_cost - rent_total, 2),
            "cheaper_on_these_assumptions": "buy" if buy_net_cost < rent_total else "rent",
            "home_value_at_horizon": round(home_value, 2),
            "loan_balance_at_horizon": round(balance, 2),
            "equity_at_horizon": round(home_value - balance, 2),
            "label": "arithmetic on stated assumptions, not a prediction or financial advice"}

def investment_metrics(price, monthly_rent, vacancy_pct=0.0,
                       annual_expenses=0.0, down_payment=None,
                       annual_rate_pct=None, mortgage_years=None,
                       closing_costs=0.0) -> dict:
    if price <= 0: raise ValueError("price must be > 0")
    gross = monthly_rent * 12
    effective = gross * (1 - vacancy_pct/100)
    noi = effective - annual_expenses
    out = {"assumptions": {"price": price, "monthly_rent": monthly_rent,
           "vacancy_pct": vacancy_pct, "annual_expenses": annual_expenses,
           "down_payment": down_payment, "annual_rate_pct": annual_rate_pct,
           "mortgage_years": mortgage_years, "closing_costs": closing_costs},
           "gross_annual_rent": round(gross, 2),
           "effective_annual_rent": round(effective, 2),
           "noi": round(noi, 2), "cap_rate_pct": round(noi/price*100, 2)}
    if down_payment is None or annual_rate_pct is None or mortgage_years is None:
        out["annual_cash_flow"] = _unavail("needs down_payment, annual_rate_pct and mortgage_years")
        out["cash_on_cash_pct"] = _unavail("needs down_payment, annual_rate_pct and mortgage_years")
        return out
    loan = price - down_payment
    debt = monthly_payment(loan, annual_rate_pct, mortgage_years) * 12 if loan > 0 else 0.0
    cash_flow = noi - debt
    cash_in = down_payment + closing_costs
    out["annual_debt_service"] = round(debt, 2)
    out["annual_cash_flow"] = round(cash_flow, 2)
    out["cash_on_cash_pct"] = (round(cash_flow/cash_in*100, 2) if cash_in > 0
                               else _unavail("cash invested (down + closing) is 0"))
    return out

def savings_plan(target, saved=0.0, monthly_contribution=None, months=None,
                 annual_return_pct=0.0, start_date=None) -> dict:
    """Give monthly_contribution -> months/date needed; give months ->
    monthly needed. Optional return compounds monthly (assumption, echoed)."""
    if target <= 0 or saved < 0: raise ValueError("target > 0, saved >= 0")
    start = date.fromisoformat(start_date) if start_date else date.today()
    r = annual_return_pct / 100 / 12
    gap = target - saved
    out = {"target": target, "already_saved": saved, "gap": round(max(gap, 0), 2),
           "annual_return_pct_assumption": annual_return_pct,
           "start_date": start.isoformat()}
    if gap <= 0:
        out.update({"status": "already_at_target", "months_needed": 0,
                    "monthly_needed": 0.0}); return out
    if monthly_contribution is None and months is None:
        out["monthly_needed"] = _unavail("supply monthly_contribution or months")
        out["months_needed"] = _unavail("supply monthly_contribution or months")
        return out
    if months is not None:
        if months <= 0: raise ValueError("months must be > 0")
        future_saved = saved * (1+r)**months
        need = target - future_saved
        monthly = need/months if r == 0 else need * r / ((1+r)**months - 1)
        out.update({"months": months, "monthly_needed": round(max(monthly, 0), 2)})
    if monthly_contribution is not None:
        if monthly_contribution <= 0: raise ValueError("monthly_contribution must be > 0")
        bal, m = float(saved), 0
        while bal < target and m < 1200:
            bal = bal * (1+r) + monthly_contribution; m += 1
        y = start.year + (start.month - 1 + m) // 12
        mo = (start.month - 1 + m) % 12 + 1
        out.update({"monthly_contribution": monthly_contribution,
                    "months_needed": m,
                    "projected_date": date(y, mo, min(start.day, 28)).isoformat(),
                    "projected_balance": round(bal, 2)})
    return out

def score_properties(properties, weights) -> dict:
    """properties: [{name, scores:{criterion:0-10}}]; weights {criterion:w}.
    Missing criterion scores are excluded (weights renormalised) and named,
    with coverage % - never filled in."""
    if not properties or not weights:
        raise ValueError("properties and weights are both required")
    if any(w <= 0 for w in weights.values()):
        raise ValueError("weights must be > 0")
    total_w = sum(weights.values()); ranked = []
    for prop in properties:
        scores = prop.get("scores") or {}
        for c, v in scores.items():
            if not 0 <= v <= 10: raise ValueError(f"score for {c} must be 0-10")
        present = {c: scores[c] for c in weights if c in scores}
        missing = [c for c in weights if c not in scores]
        pw = sum(weights[c] for c in present)
        score = (sum(scores[c]*weights[c] for c in present)/pw) if pw else None
        ranked.append({"name": prop.get("name", "unnamed"),
                       "weighted_score": round(score, 2) if score is not None else None,
                       "available": score is not None,
                       "coverage_pct": round(pw/total_w*100, 1),
                       "missing_criteria": missing,
                       "scores": present})
    ranked.sort(key=lambda x: (x["weighted_score"] is None,
                               -(x["weighted_score"] or 0)))
    return {"weights": weights, "scale": "0-10 per criterion, user-scored",
            "ranked": ranked}
