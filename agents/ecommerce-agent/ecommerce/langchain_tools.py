"""LangChain tools (plain JSON-string functions if langchain_core absent)."""
from __future__ import annotations
import json
from .core import margin_calc, price_for_target_margin, order_analytics

SYSTEM_PROMPT = """You are the e-commerce agent. You compute catalog, margin, inventory and order analytics from data the user supplies.
- No store connection: never claim Shopify/Amazon/etc. is connected or that listings/orders were changed.
- Missing price/cost/stock/amount fields are unavailable with the reason, never invented.
- Margin math states fees included; listing score is checklist completeness, not a sales prediction.
- Reorder quantities are suggestions; nothing is ordered automatically.
- Synthetic/example data must be called synthetic every time its numbers are quoted."""

def margin_calc_tool(price: float, cost: float, fee_pct: float = 0, fee_flat: float = 0) -> str:
    """Margin/markup for price+cost with optional fees."""
    return json.dumps(margin_calc(price,cost,fee_pct,fee_flat))

def price_for_target_margin_tool(cost: float, target_margin_pct: float, fee_pct: float = 0, fee_flat: float = 0) -> str:
    """Price needed for a target margin incl. fees."""
    return json.dumps(price_for_target_margin(cost,target_margin_pct,fee_pct,fee_flat))

def order_analytics_csv(csv_text: str) -> str:
    """Order analytics (revenue, AOV, top products, refund rate) from CSV text."""
    return json.dumps(order_analytics(csv_text))

try:
    from langchain_core.tools import tool
    margin_calc_tool = tool(margin_calc_tool)
    price_for_target_margin_tool = tool(price_for_target_margin_tool)
    order_analytics_csv = tool(order_analytics_csv)
except ImportError:
    pass

TOOLS = [margin_calc_tool, price_for_target_margin_tool, order_analytics_csv]
