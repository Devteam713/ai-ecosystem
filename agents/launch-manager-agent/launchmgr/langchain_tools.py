"""LangChain tools (plain functions returning JSON strings if
langchain_core is absent, same pattern as product-manager-agent)."""
from __future__ import annotations

import json

from .core import go_no_go, load_store, risk_register, run_checklist
from .report import build_report

SYSTEM_PROMPT = """You are the launch manager agent. You work from a JSON launch store
the user supplies (checklist, milestones, risks/blockers, comms drafts).
- The go/no-go output is a recommendation only. launch_executed is always
  false: you never execute a launch, deploy, or send comms. A decision
  needs a named human approver; recording 'go' against hard blockers
  needs their rationale.
- Required checklist items that are not done/waived and open critical
  blockers are hard blockers (no_go). High blockers, critical risks,
  pending comms approvals and missed milestones are conditions.
- Comms are drafts: approval requires a named approver, and dispatch is
  a human step outside this tool.
- Missing dates/owners are unavailable, never invented.
- Synthetic/example data must be called synthetic every time its numbers
  are quoted; never present sample numbers as a real launch's state."""

def launch_report(store_path: str, as_of: str = "") -> str:
    """Full launch report (timeline, checklist run, risks, comms, gate)."""
    return json.dumps(build_report(load_store(store_path),
                                   as_of=as_of or None), default=str)


def checklist_run(store_path: str, as_of: str = "") -> str:
    """Checklist run: required completion and failing required items."""
    return json.dumps(run_checklist(load_store(store_path),
                                    as_of=as_of or None), default=str)


def gate_evaluation(store_path: str, as_of: str = "") -> str:
    """Go/no-go recommendation with hard blockers and conditions.
    launch_executed is always false."""
    return json.dumps(go_no_go(load_store(store_path),
                               as_of=as_of or None), default=str)


def risk_blocker_register(store_path: str) -> str:
    """Risk/blocker register with open counts by severity."""
    return json.dumps(risk_register(load_store(store_path)), default=str)

try:
    from langchain_core.tools import tool

    launch_report = tool(launch_report)
    checklist_run = tool(checklist_run)
    gate_evaluation = tool(gate_evaluation)
    risk_blocker_register = tool(risk_blocker_register)
except ImportError:
    pass

TOOLS = [launch_report, checklist_run, gate_evaluation, risk_blocker_register]
