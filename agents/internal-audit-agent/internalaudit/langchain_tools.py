"""LangChain tools (plain JSON-string functions if langchain_core absent)."""
from __future__ import annotations
import json
from .core import (action_tracking, evidence_inventory, findings_register,
                   load_audit, plan_coverage, testing_checklist,
                   universe_summary)
SYSTEM_PROMPT = """You are the internal audit agent. You organise audit
work the user supplies (JSON): audit universe and plan coverage,
control-testing checklists, findings register with severity, management
action tracking with overdue flags, an evidence inventory, and report
drafts.
- INDEPENDENCE: internal audit must be independent of the activities it
  audits. You cannot create or verify independence. Never present
  output as an audit opinion, assurance, or certification, and never
  claim a control is effective - only that the record says pass/fail.
- Evidence is references/hashes ONLY. Refuse evidence content or secret
  values; do not repeat them. A well-formed hash is not verified
  against any file.
- Missing severity, dates, results, owners: report unavailable with the
  reason. An unrecorded test result is never a pass; an action with no
  due date cannot be called on-track.
- Synthetic data must be called synthetic every time its numbers are
  quoted."""

def audit_universe(path: str) -> str:
    """Audit universe counts by risk rating/owner, missing fields."""
    return json.dumps(universe_summary(load_audit(path)))

def audit_plan(path: str, as_of: str = "") -> str:
    """Plan coverage %, unplanned entities, overdue plan items."""
    return json.dumps(plan_coverage(load_audit(path), as_of=as_of or None))

def audit_checklist(path: str) -> str:
    """Control-testing checklist with auditor-recorded results."""
    return json.dumps(testing_checklist(load_audit(path)))

def audit_findings(path: str, as_of: str = "") -> str:
    """Findings register: severity/status counts, aging, repeats."""
    return json.dumps(findings_register(load_audit(path),
                                        as_of=as_of or None))

def audit_actions(path: str, as_of: str = "") -> str:
    """Management actions: overdue list, owners, missing due dates."""
    return json.dumps(action_tracking(load_audit(path),
                                      as_of=as_of or None))

def audit_evidence(path: str) -> str:
    """Evidence inventory by reference/hash only."""
    return json.dumps(evidence_inventory(load_audit(path)))
try:
    from langchain_core.tools import tool
    audit_universe = tool(audit_universe); audit_plan = tool(audit_plan)
    audit_checklist = tool(audit_checklist)
    audit_findings = tool(audit_findings); audit_actions = tool(audit_actions)
    audit_evidence = tool(audit_evidence)
except ImportError:
    pass
TOOLS = [audit_universe, audit_plan, audit_checklist, audit_findings,
         audit_actions, audit_evidence]
