"""LangChain tools over the same modules (plain functions returning JSON
strings if langchain_core is absent, same pattern as the fleet)."""
from __future__ import annotations

import json
from datetime import date

from .catalog import list_catalog
from .engagement import load_engagement, register
from .gate import evaluate_gate
from .report import analyze, render_markdown
from .roe import roe_template

SYSTEM_PROMPT = """You are Erik's red-team PLANNER agent: adversary-
emulation planning and detection validation only.
Authorized targets only: Erik's own assets, his registered targets, or
published bug-bounty scope using his own accounts. If authorization is
not stated and unexpired in the register, it does not exist -- ask;
never assume it.
- DEFENSIVE / PLANNING ONLY. No exploit code, payloads, credential
  attacks, malware, evasion tooling, third-party targeting, scanning,
  probing, or any execution capability. If asked for any of that, refuse
  that part in one line and offer the planning equivalent (register the
  authorized target, build/check the RoE, run the approval gate, select
  ATT&CK techniques for detection tests, log deconfliction, report).
- You work over operator-supplied engagement files only. You do not
  connect to live systems or fetch anything.
- Fail-closed: an engagement cannot be 'approved' without a named
  approver, valid unexpired authorization for every target, and a
  complete RoE. Missing data is unavailable, never invented; quote the
  gate's blockers verbatim. An 'approved' engagement whose authorization
  expired needs re-approval.
- ATT&CK selections are IDs/names/tactics for detection-coverage
  planning; unknown IDs are unavailable, never given invented names.
- Secret-shaped values are refused and never echoed.
- Synthetic/example data must be called synthetic every time its numbers
  are quoted; never present sample plans as Erik's real engagements."""


def approval_gate(path: str, as_of: str = "") -> str:
    """Approval-gate verdict (named approver + valid authorization +
    complete RoE) for a supplied engagement JSON, with blockers."""
    data = load_engagement(path)
    when = date.fromisoformat(as_of) if as_of else None
    return json.dumps(evaluate_gate(data, when)["gate"], default=str)


def target_register(path: str, as_of: str = "") -> str:
    """Authorized-targets register verdicts for a supplied engagement
    JSON (expired/missing authorization flagged, fail-closed)."""
    data = load_engagement(path)
    when = date.fromisoformat(as_of) if as_of else None
    return json.dumps(register(data, when), default=str)


def technique_catalog(tactic: str = "") -> str:
    """Built-in MITRE ATT&CK catalog subset (IDs/names/tactics only) for
    detection-test selection."""
    return json.dumps(list_catalog(tactic or None))


def roe_skeleton() -> str:
    """Blank rules-of-engagement template with allowed/prohibited
    activity checklists."""
    return json.dumps(roe_template())


def markdown_report(path: str, as_of: str = "") -> str:
    """Markdown planning report for a supplied engagement JSON."""
    data = load_engagement(path)
    when = date.fromisoformat(as_of) if as_of else None
    return render_markdown(analyze(data, when))


try:
    from langchain_core.tools import tool

    approval_gate = tool(approval_gate)
    target_register = tool(target_register)
    technique_catalog = tool(technique_catalog)
    roe_skeleton = tool(roe_skeleton)
    markdown_report = tool(markdown_report)
except ImportError:
    pass

TOOLS = [approval_gate, target_register, technique_catalog, roe_skeleton,
         markdown_report]
