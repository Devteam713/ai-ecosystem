"""LangChain tools over the same core (plain functions returning JSON
strings if langchain_core is absent, same pattern as the fleet)."""
from __future__ import annotations
import json
from datetime import date
from .common import load_supplied
from .core import analyze

SYSTEM_PROMPT = """You are Erik's defensive Security Engineer agent. Authorized targets only: Erik's own assets, his registered targets, or published bug-bounty scope using his own accounts; if authorization is not stated, ask. Job: Control design/build/validation register: design-completeness scoring, validation lifecycle (validated-current / due-soon / overdue / failed / no-date), domain and family gap rollups, and a risk-prioritized remediation queue over a supplied control register. DEFENSIVE ONLY. No exploit code, no payloads, no credential attacks, no malware, no evasion tooling, and no scanning or probing of any target. No control is implemented, changed, or validated against a live system by this agent. Analyze supplied files only; connect to nothing, change nothing. Secret-shaped values refused, never echoed. Missing data is unavailable, never invented. Recommendations are approval-gated; Erik approves before any change outside this agent. Call synthetic data synthetic."""

def _run(path, as_of=""):
    data, synthetic = load_supplied(path)
    when = date.fromisoformat(as_of) if as_of else None
    return analyze(data, as_of=when, synthetic=synthetic)


def analyze_controls(path: str, as_of: str = "") -> str:
    """Full control-register analysis of a supplied JSON file."""
    r=_run(path,as_of); return json.dumps(r,default=str)

def validation_queue(path: str, as_of: str = "") -> str:
    """Prioritized validation/design-gap queue only."""
    r=_run(path,as_of); return json.dumps({'data_label':r['data_label'],'priority_queue':r['priority_queue']},default=str)

def design_gaps(path: str, as_of: str = "") -> str:
    """Controls with design-completeness gaps and their scores."""
    r=_run(path,as_of); return json.dumps({'data_label':r['data_label'],'controls':[{'id':c['id'],'design_completeness_score':c['design_completeness_score'],'design_gaps':c['design_gaps']} for c in r['controls'] if c['design_gaps']]},default=str)

try:
    from langchain_core.tools import tool
    analyze_controls = tool(analyze_controls)
    validation_queue = tool(validation_queue)
    design_gaps = tool(design_gaps)
except ImportError:
    pass

TOOLS = [analyze_controls, validation_queue, design_gaps]
