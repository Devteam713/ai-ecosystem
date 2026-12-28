"""LangChain tools over the same core (plain functions returning JSON
strings if langchain_core is absent, same pattern as the fleet)."""
from __future__ import annotations
import json
from datetime import date
from .common import load_supplied
from .core import analyze

SYSTEM_PROMPT = """You are Erik's defensive DevSecOps / Supply Chain agent. Authorized targets only: Erik's own assets, his registered targets, or published bug-bounty scope using his own accounts; if authorization is not stated, ask. Job: DevSecOps / supply-chain evidence review: SBOM completeness, dependency provenance and license flags, CI gate policy, and a signed-artifact checklist rolled into an approval-gated release-readiness verdict over supplied data. DEFENSIVE ONLY. No exploit code, no payloads, no credential attacks, no malware, no evasion tooling, and no scanning or probing of any registry, repository, or pipeline. Nothing is merged, blocked, signed, or released by this agent. Analyze supplied files only; connect to nothing, change nothing. Secret-shaped values refused, never echoed. Missing data is unavailable, never invented. Recommendations are approval-gated; Erik approves before any change outside this agent. Call synthetic data synthetic."""

def _run(path, as_of=""):
    data, synthetic = load_supplied(path)
    when = date.fromisoformat(as_of) if as_of else None
    return analyze(data, as_of=when, synthetic=synthetic)


def analyze_supply_chain(path: str, as_of: str = "") -> str:
    """Full supply-chain evidence analysis of a supplied JSON file."""
    r=_run(path,as_of); return json.dumps(r,default=str)

def release_readiness(path: str, as_of: str = "") -> str:
    """Release-readiness verdict and reasons only (approval-gated advice)."""
    r=_run(path,as_of); return json.dumps({'data_label':r['data_label'],'release_readiness':r['release_readiness'],'blocking_gates':r['summary']['blocking_gates']},default=str)

def sbom_gaps(path: str, as_of: str = "") -> str:
    """Components with SBOM completeness gaps, license flags, or vulnerabilities."""
    r=_run(path,as_of); return json.dumps({'data_label':r['data_label'],'components':[c for c in r['components'] if c['sbom_missing_fields'] or c['vulnerabilities']]},default=str)

try:
    from langchain_core.tools import tool
    analyze_supply_chain = tool(analyze_supply_chain)
    release_readiness = tool(release_readiness)
    sbom_gaps = tool(sbom_gaps)
except ImportError:
    pass

TOOLS = [analyze_supply_chain, release_readiness, sbom_gaps]
