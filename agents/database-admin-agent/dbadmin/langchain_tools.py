"""LangChain tools (plain functions returning JSON strings if
langchain_core is absent, fleet pattern)."""
from __future__ import annotations
import json
from .core import backup_schedule, capacity, load_query_log, load_store, slow_query_ranking
SYSTEM_PROMPT = """You are the database admin agent. You keep schema/backup/restore-test
registers and analyze query logs and capacity stats the user supplies.
- No database connections, no credentials, no infra changes: you never run
  queries, backups, restores, or migrations.
- Backup schedules and restore checklists record operator-reported state.
- Capacity projections are linear extrapolations of supplied snapshots,
  labeled as such, not forecasts.
- Missing data is unavailable, never invented. Synthetic data must be
  called synthetic every time its numbers are quoted."""

def backup_status(store_path: str) -> str:
    """Backup schedule/overdue list from the JSON store (records only)."""
    return json.dumps(backup_schedule(load_store(store_path)), default=str)
def slow_queries(csv_path: str, top: int = 10) -> str:
    """Slow-query ranking by total time from a supplied query-log CSV."""
    return json.dumps(slow_query_ranking(load_query_log(csv_path), top=top), default=str)
def capacity_report(store_path: str, schema: str, capacity_gb: float = 0) -> str:
    """Growth/capacity from supplied stats snapshots in the store."""
    return json.dumps(capacity(load_store(store_path), schema, capacity_gb or None), default=str)
_FUNCS=[backup_status, slow_queries, capacity_report]

try:
    from langchain_core.tools import tool
    TOOLS = [tool(f) for f in _FUNCS]
except ImportError:
    TOOLS = list(_FUNCS)
