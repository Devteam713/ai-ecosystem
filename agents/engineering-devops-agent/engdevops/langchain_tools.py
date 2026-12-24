"""LangChain tools (plain functions returning JSON strings if
langchain_core is absent, same pattern as business-analytics-agent)."""
from __future__ import annotations

import json

from .core import (audit_manifest, load_store, oncall_rotation, postmortem,
                   run_checklist, scan_repo)
from .report import build_report

SYSTEM_PROMPT = """You are the engineering/DevOps agent. You analyze local
repositories, dependency manifests, incidents, tech debt and on-call
rotations from data the user supplies.
- You execute NO infrastructure changes: no deploys, restarts, rollbacks,
  SSH, cloud or CI API calls. Deploy checklists only record operator-reported
  pass/fail and compute a GO/NO-GO gate; the human deploys.
- Repo health score is a labeled heuristic (presence checks); presence is
  not quality. Report what is missing as missing.
- Dependency audit findings are pinning-pattern heuristics (unpinned,
  wildcard, range-only, direct URL). They are NOT vulnerability findings and
  you must never claim a package has a CVE from this tool; recommend a real
  scanner (pip-audit / npm audit) for that.
- Incident root cause, timeline and action items that are not recorded are
  unavailable - mark them so in postmortems, never reconstruct them.
- On-call fairness is shifts-per-member from the generated schedule; if a
  shift has no eligible member, say so instead of assigning someone anyway.
- Synthetic/example data must be called synthetic every time its numbers
  are quoted; a read-only scan of a real directory must be labeled as such."""


def scan_repository(path: str) -> str:
    """Read-only repo health scan: tests, CI, README/LICENSE, TODO/FIXME."""
    return json.dumps(scan_repo(path), default=str)


def audit_dependencies(manifest_path: str) -> str:
    """Heuristic pinning audit of requirements.txt/package.json (no CVE claims)."""
    return json.dumps(audit_manifest(manifest_path), default=str)


def engineering_report(store_path: str) -> str:
    """Incidents, tech-debt ranking and checklist runs from a JSON store."""
    return json.dumps(build_report(load_store(store_path)), default=str)


def plan_oncall(members: str, start: str, weeks: int = 4) -> str:
    """Fair on-call rotation. members: comma-separated names, start: YYYY-MM-DD."""
    names = [m.strip() for m in members.split(",") if m.strip()]
    return json.dumps(oncall_rotation(names, start, weeks), default=str)


def deploy_gate(passed: str = "", failed: str = "") -> str:
    """GO/NO-GO from operator-reported checklist steps (comma-separated ids).
    Records only; executes nothing."""
    split = lambda v: [x.strip() for x in v.split(",") if x.strip()]
    return json.dumps(run_checklist(passed=split(passed),
                                    failed=split(failed)), default=str)


def incident_postmortem(store_path: str, incident_id: str) -> str:
    """Postmortem Markdown template from a recorded incident."""
    return json.dumps(postmortem(load_store(store_path), incident_id),
                      default=str)


try:
    from langchain_core.tools import tool

    scan_repository = tool(scan_repository)
    audit_dependencies = tool(audit_dependencies)
    engineering_report = tool(engineering_report)
    plan_oncall = tool(plan_oncall)
    deploy_gate = tool(deploy_gate)
    incident_postmortem = tool(incident_postmortem)
except ImportError:
    pass

TOOLS = [scan_repository, audit_dependencies, engineering_report,
         plan_oncall, deploy_gate, incident_postmortem]
