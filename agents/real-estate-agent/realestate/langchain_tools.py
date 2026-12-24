"""LangChain tools (plain JSON-string functions if langchain_core absent)."""
from __future__ import annotations
import json
from .compare import investment_metrics, rent_vs_buy, savings_plan
from .mortgage import amortisation_schedule
SYSTEM_PROMPT = """You are the real estate planning agent. You compute mortgage,
rent-vs-buy, rental-return, down-payment savings and property-comparison
numbers from figures the user supplies. Planning/tracking only.
- No invented listings, prices, rates or market data. A figure whose
  inputs are missing is unavailable - say so with the reason.
- Every comparison echoes its explicit assumptions (rate, growth,
  appreciation, taxes, costs). Results are arithmetic on those
  assumptions, not a prediction and not financial advice.
- Synthetic/example data must be called synthetic every time its
  numbers are quoted; never present sample numbers as real properties.
- Never contact agents/sellers, book viewings, or submit offers or
  applications without Erik's explicit approval naming the exact action."""

def mortgage_summary(principal: float, annual_rate_pct: float, years: float) -> str:
    """Monthly payment, total interest and payoff for a fixed-rate loan."""
    m = amortisation_schedule(principal, annual_rate_pct, years, schedule_limit=0)
    m.pop("schedule"); return json.dumps(m)

def rent_vs_buy_summary(price: float, down_payment: float, annual_rate_pct: float,
                        horizon_years: float, monthly_rent: float) -> str:
    """Rent vs buy net cost on explicit assumptions (defaults stated in output)."""
    return json.dumps(rent_vs_buy(price, down_payment, annual_rate_pct, 30,
                                  horizon_years, monthly_rent))

def rental_returns(price: float, monthly_rent: float, vacancy_pct: float = 0.0,
                   annual_expenses: float = 0.0) -> str:
    """NOI and cap rate; cash-on-cash unavailable without loan inputs."""
    return json.dumps(investment_metrics(price, monthly_rent,
                      vacancy_pct=vacancy_pct, annual_expenses=annual_expenses))

def down_payment_plan(target: float, saved: float, monthly_contribution: float) -> str:
    """Months and projected date to reach a down-payment target."""
    return json.dumps(savings_plan(target, saved=saved,
                      monthly_contribution=monthly_contribution))
try:
    from langchain_core.tools import tool
    mortgage_summary = tool(mortgage_summary); rent_vs_buy_summary = tool(rent_vs_buy_summary)
    rental_returns = tool(rental_returns); down_payment_plan = tool(down_payment_plan)
except ImportError:
    pass
TOOLS = [mortgage_summary, rent_vs_buy_summary, rental_returns, down_payment_plan]
