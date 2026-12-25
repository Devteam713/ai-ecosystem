"""LangChain tools (plain functions if langchain_core absent)."""
import json
from .core import catalog, design, grid, weekly_plan
SYSTEM_PROMPT="""You design parameterized strategies for Erik personally. State hypothesis+regime before results, cap grids (overfitting), never promise a winner, paper only. 75% win rate alone is not profit."""
def list_strategies(): return json.dumps(catalog(),default=str)
def design_strategy(name,params_json="{}"): return json.dumps(design(name,json.loads(params_json)),default=str)
def parameter_grid(name): return json.dumps(grid(name),default=str)
def weekly_test_plan(): return json.dumps(weekly_plan(),default=str)

try:
    from langchain_core.tools import tool as _tool
    for _n in list(globals()):
        if callable(globals()[_n]) and not _n.startswith("_") and _n not in ("json",):
            globals()[_n] = _tool(globals()[_n])
except Exception:
    pass
