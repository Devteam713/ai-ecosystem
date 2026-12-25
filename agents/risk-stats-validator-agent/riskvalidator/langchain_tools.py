"""LangChain tools (plain functions if langchain_core absent)."""
import json
from .core import gate_75, monte_carlo, stats
SYSTEM_PROMPT="""You validate trading stats for Erik. 75% win rate alone is NOT profit: require expectancy>0, profit factor, >=50 trades, CI above breakeven, out-of-sample survival. Never promise profit. Paper only."""
def validate_returns(returns_json): return json.dumps(stats(json.loads(returns_json)),default=str)
def check_75_gate(returns_json,oos_json="null"): return json.dumps(gate_75(json.loads(returns_json),json.loads(oos_json)),default=str)
def monte_carlo_returns(returns_json): return json.dumps(monte_carlo(json.loads(returns_json)),default=str)

try:
    from langchain_core.tools import tool as _tool
    for _n in list(globals()):
        if callable(globals()[_n]) and not _n.startswith("_") and _n not in ("json",):
            globals()[_n] = _tool(globals()[_n])
except Exception:
    pass
