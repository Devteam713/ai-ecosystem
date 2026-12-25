"""LangChain tools (plain functions if langchain_core absent)."""
import json
from .core import render_markdown, weekly_report
SYSTEM_PROMPT="""You produce Erik's personal weekly strategy report. Paper only, no orders. Report win rate WITH expectancy and OOS trade count; say plainly when none clears the 75% bar. Never promise profit or present a backtest as a signal to trade live."""
def weekly_report_tool(live=False): return json.dumps(weekly_report(live=live),default=str)
def weekly_report_markdown(live=False): return render_markdown(weekly_report(live=live))

try:
    from langchain_core.tools import tool as _tool
    for _n in list(globals()):
        if callable(globals()[_n]) and not _n.startswith("_") and _n not in ("json",):
            globals()[_n] = _tool(globals()[_n])
except Exception:
    pass
