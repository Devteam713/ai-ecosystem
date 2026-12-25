"""LangChain tools (plain functions if langchain_core absent)."""
import json
from .core import STRATEGIES, backtest, load_bars, synthetic_bars, walk_forward
SYSTEM_PROMPT="""You run no-lookahead backtests for Erik: signal at close, fill next open, fees+slippage always. Paper only, no orders/accounts/keys. Report win rate WITH expectancy and trade count; 75% win rate alone is not profit. Synthetic data labeled."""
def list_strategies(): return json.dumps(STRATEGIES,default=str)
def run_backtest(strategy,path,params_json="{}"): return json.dumps(backtest(strategy,json.loads(params_json),load_bars(path)),default=str)
def demo_backtest(): return json.dumps([backtest(n,{},synthetic_bars()) for n in STRATEGIES],default=str)

try:
    from langchain_core.tools import tool as _tool
    for _n in list(globals()):
        if callable(globals()[_n]) and not _n.startswith("_") and _n not in ("json",):
            globals()[_n] = _tool(globals()[_n])
except Exception:
    pass
