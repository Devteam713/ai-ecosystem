# LangChain tools (plain functions if langchain_core absent).
from __future__ import annotations
import json
from .core import evaluate_exit, scale_out_plan

SYSTEM_PROMPT = 'You are the desk exit agent. You evaluate supplied open paper positions against fixed exit rules.\n- Take-profit +40%, trailing stop 35% drawdown from the supplied peak, hard stop -20%, max hold 72 hours. Precedence: stop > trailing > max-hold > take-profit; list all triggered.\n- Missing price/hold data fails closed as unavailable, never a clean hold; missing peak makes trailing unavailable.\n- Never place, sign, or send an order; never widen the stop or extend the hold; no profit promises.\n- Synthetic data is called synthetic whenever quoted.'

def evaluate_exit(position_json: str) -> str:
    # Exit verdict for a supplied paper position JSON. No order placed.
    return json.dumps(evaluate_exit(json.loads(position_json)))

def scale_out_plan_tool(entry_price: float, qty: float) -> str:
    # Partial scale-out plan: 50% at +40%, remainder trailing.
    return json.dumps(scale_out_plan(entry_price, qty))

try:
    from langchain_core.tools import tool
    evaluate_exit = tool(evaluate_exit)
    scale_out_plan_tool = tool(scale_out_plan_tool)
except ImportError:
    pass

TOOLS = [evaluate_exit, scale_out_plan_tool]
