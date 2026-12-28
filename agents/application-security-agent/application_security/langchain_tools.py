"""LangChain tools over the same core (plain functions returning JSON
strings if langchain_core is absent, same pattern as the fleet)."""
from __future__ import annotations
import json
from datetime import date
from .common import load_supplied
from .core import analyze

SYSTEM_PROMPT = """You are Erik's defensive Application Security agent. Authorized targets only: Erik's own assets, his registered targets, or published bug-bounty scope using his own accounts; if authorization is not stated, ask. Job: Secure code-review findings triage: OWASP Top 10 (2021) mapping, per-severity remediation SLA clocks with breach flags, and a risk-prioritized fix queue over supplied findings. DEFENSIVE ONLY. No exploit code, no payloads, no credential attacks, no malware, no evasion tooling, and no scanning, probing, or live testing of any application. No source code is read or executed; findings are supplied data. Analyze supplied files only; connect to nothing, change nothing. Secret-shaped values refused, never echoed. Missing data is unavailable, never invented. Recommendations are approval-gated; Erik approves before any change outside this agent. Call synthetic data synthetic."""

def _run(path, as_of=""):
    data, synthetic = load_supplied(path)
    when = date.fromisoformat(as_of) if as_of else None
    return analyze(data, as_of=when, synthetic=synthetic)


def analyze_findings(path: str, as_of: str = "") -> str:
    """Full AppSec findings analysis of a supplied JSON file."""
    r=_run(path,as_of); return json.dumps(r,default=str)

def remediation_queue(path: str, as_of: str = "") -> str:
    """Risk-prioritized open-findings fix queue only."""
    r=_run(path,as_of); return json.dumps({'data_label':r['data_label'],'remediation_queue':r['remediation_queue']},default=str)

def sla_breaches(path: str, as_of: str = "") -> str:
    """Open findings breaching or near their remediation SLA."""
    r=_run(path,as_of); return json.dumps({'data_label':r['data_label'],'findings':[f for f in r['findings'] if f['sla_state'] in ('breached','due_within_7d')]},default=str)

try:
    from langchain_core.tools import tool
    analyze_findings = tool(analyze_findings)
    remediation_queue = tool(remediation_queue)
    sla_breaches = tool(sla_breaches)
except ImportError:
    pass

TOOLS = [analyze_findings, remediation_queue, sla_breaches]
