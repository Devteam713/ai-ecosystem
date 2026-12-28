"""LangChain tools (plain functions returning JSON strings if
langchain_core is absent, same pattern as product-manager-agent)."""
from __future__ import annotations

import json

from .core import (analyze_pricing_file, competitor_register,
                   elasticity_scenario, load_store, quote)
from .report import build_report

SYSTEM_PROMPT = """You are the pricing agent. You work from a JSON pricing store the
user supplies (plans, competitors, discounts, price changes).
- Elasticity output is a MODEL ESTIMATE under explicit assumptions, not
  a forecast. Always quote the assumptions and caveat with the numbers.
  Elasticity is supplied by the user, never defaulted.
- Competitor prices are supplied records with source/as_of; never scrape
  or invent a competitor price, and flag missing prices as unavailable.
- Discounts apply only after a named human approver approves; a pending
  discount has no effective price. You never change billing.
- Price changes require a named approver and are logged.
- Synthetic/example data must be called synthetic every time its numbers
  are quoted; never present sample prices as real pricing."""

def pricing_report(store_path: str, own_plan_id: str = "") -> str:
    """Full pricing report (plans, quotes, competitors, discounts,
    price change log)."""
    return json.dumps(build_report(load_store(store_path),
                                   own_plan_id=own_plan_id or None),
                      default=str)


def plan_quote(store_path: str, plan_id: str, units: float = 0) -> str:
    """Quote a tier/usage/bundle plan; usage needs units."""
    return json.dumps(quote(load_store(store_path), plan_id,
                            units=units or None), default=str)


def elasticity_estimate(current_price: float, proposed_price: float,
                        current_units: float, elasticity: float,
                        assumption: str) -> str:
    """Constant-elasticity MODEL ESTIMATE with an explicit assumption.
    Not a forecast."""
    return json.dumps(elasticity_scenario(
        current_price, proposed_price, current_units, elasticity,
        [assumption]), default=str)


def competitor_prices(store_path: str, own_plan_id: str = "") -> str:
    """Competitor price register (supplied data) vs an own plan."""
    return json.dumps(competitor_register(load_store(store_path),
                                          own_plan_id=own_plan_id or None),
                      default=str)

def analyze_pricing(path: str) -> str:
    """Validate + summarize a supplied pricing JSON file (read-only,
    fail-closed on missing/empty/secret-shaped input)."""
    return json.dumps(analyze_pricing_file(path), default=str)


try:
    from langchain_core.tools import tool

    pricing_report = tool(pricing_report)
    plan_quote = tool(plan_quote)
    elasticity_estimate = tool(elasticity_estimate)
    competitor_prices = tool(competitor_prices)
    analyze_pricing = tool(analyze_pricing)
except ImportError:
    pass

TOOLS = [pricing_report, plan_quote, elasticity_estimate,
         competitor_prices, analyze_pricing]
