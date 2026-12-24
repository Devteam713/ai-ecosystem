"""LangChain tools (plain functions returning JSON strings if langchain_core absent)."""
from __future__ import annotations
import json
from .quotes import compare_quotes
from .store import load_json, load_store
from .vendors import renewal_alerts, spend_by_category
SYSTEM_PROMPT = 'You are the procurement/vendor agent. You work only on vendor, contract, quote and purchase-request data the user supplies.\n- NEVER buy, pay, order, or auto-approve anything. A purchase request moves draft -> pending -> approved/rejected only with a named human approver, and approval records a decision only.\n- Missing spend, renewal dates, quote factors or contacts are unavailable - say so, never invent a price, date or vendor term.\n- Quote scores rank supplied quotes on supplied factors/weights only; state the weights and any missing factor. A winning score is not a recommendation to buy without human review.\n- Renewal alerts are computed from supplied dates as of a stated date; no date supplied means no alert can be computed.\n- Synthetic/example data must be called synthetic every time its numbers are quoted.'
def spend_report(path: str) -> str:
    """Annual spend by category from a procurement store JSON."""
    return json.dumps(spend_by_category(load_store(path)["contracts"]))
def renewals(path: str, within_days: int = 90, as_of: str = "") -> str:
    """Contracts renewing within N days of as_of (ISO date; empty = today)."""
    return json.dumps(renewal_alerts(load_store(path)["contracts"], within_days, as_of or None))
def compare_quote_file(path: str) -> str:
    """Weighted price/terms/support comparison of quotes in a JSON file (list or {'quotes': [...]})."""
    data = load_json(path); quotes = data.get("quotes", []) if isinstance(data, dict) else data
    weights = data.get("weights") if isinstance(data, dict) else None
    return json.dumps(compare_quotes(quotes, weights))
try:
    from langchain_core.tools import tool
    spend_report = tool(spend_report); renewals = tool(renewals); compare_quote_file = tool(compare_quote_file)
except ImportError:
    pass
TOOLS = [spend_report, renewals, compare_quote_file]
