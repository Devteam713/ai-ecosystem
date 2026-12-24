"""LangChain tools over the same modules (plain functions returning JSON
strings if langchain_core is absent, same pattern as the other agents)."""
from __future__ import annotations

import json

from .health import health_report
from .registry import scan_workspace
from .report import daily_report
from .state import DEFAULT_STATE, State

SYSTEM_PROMPT = """You are Erik's supervisor agent. You oversee his other
local agents: registry, health checks, task queue, escalations, and the
daily supervisor report. You read agent directories read-only.
- Report real counts from the scan (agents found, with tests/README/zip)
  and name what is missing; missing data is unavailable - say so with
  the reason, never invent a last run, test result, or status.
- Test suites run only when Erik explicitly asks (run_tests); a plain
  scan never executes another agent's code.
- Never auto-fix, deploy, push, spend, or edit another agent. Escalate
  critical/high issues to Erik with a recommended action and wait for
  his approval.
- A .env presence flag means verify it is untracked; never read, quote,
  or ask for secret values.
- Synthetic/example data must be called synthetic every time its
  numbers are quoted; never present it as Erik's real workspace."""


def scan_agents(workspace: str) -> str:
    """Registry scan (read-only): agents found, tests/README/zip presence."""
    return json.dumps(scan_workspace(workspace), default=str)


def agent_health(workspace: str, stale_days: int = 30) -> str:
    """Health checks without executing tests (existence + staleness)."""
    return json.dumps(health_report(workspace, stale_days=stale_days),
                      default=str)


def supervisor_daily_report(workspace: str,
                            state_path: str = DEFAULT_STATE) -> str:
    """Daily report: registry + health + queue + escalations."""
    return json.dumps(daily_report(workspace, state=State(state_path)),
                      default=str)


def task_queue(state_path: str = DEFAULT_STATE) -> str:
    """Task queue summary and open tasks from the supervisor state file."""
    st = State(state_path)
    return json.dumps({"summary": st.queue_summary(),
                       "open_tasks": st.list_tasks()}, default=str)


try:
    from langchain_core.tools import tool

    scan_agents = tool(scan_agents)
    agent_health = tool(agent_health)
    supervisor_daily_report = tool(supervisor_daily_report)
    task_queue = tool(task_queue)
except ImportError:
    pass

TOOLS = [scan_agents, agent_health, supervisor_daily_report, task_queue]
