"""LangChain tools over the same core (plain functions returning JSON
strings if langchain_core is absent, same pattern as the fleet)."""
from __future__ import annotations
import json
from datetime import date
from .common import load_supplied
from .core import analyze

SYSTEM_PROMPT = """You are Erik's defensive Cloud Security agent. Authorized targets only: Erik's own assets, his registered targets, or published bug-bounty scope using his own accounts; if authorization is not stated, ask. Job: Cloud configuration posture scoring from supplied findings: IAM, storage, network, logging, encryption, and compute categories scored with dangerous-combination flags and a remediation queue — with no cloud connection. DEFENSIVE ONLY. No exploit code, no payloads, no credential attacks, no malware, no evasion tooling, and no scanning or probing of any cloud account or resource. No cloud API is called and no configuration is changed. Analyze supplied files only; connect to nothing, change nothing. Secret-shaped values refused, never echoed. Missing data is unavailable, never invented. Recommendations are approval-gated; Erik approves before any change outside this agent. Call synthetic data synthetic."""

def _run(path, as_of=""):
    data, synthetic = load_supplied(path)
    when = date.fromisoformat(as_of) if as_of else None
    return analyze(data, as_of=when, synthetic=synthetic)


def analyze_posture(path: str, as_of: str = "") -> str:
    """Full cloud posture analysis of a supplied findings JSON file."""
    r=_run(path,as_of); return json.dumps(r,default=str)

def category_scores(path: str, as_of: str = "") -> str:
    """Per-category posture scores with stated basis only."""
    r=_run(path,as_of); return json.dumps({'data_label':r['data_label'],'posture_by_category':r['posture_by_category'],'overall':r['summary']['overall_posture_score']},default=str)

def remediation_queue(path: str, as_of: str = "") -> str:
    """Open cloud findings prioritized by severity and combination flags."""
    r=_run(path,as_of); return json.dumps({'data_label':r['data_label'],'remediation_queue':r['remediation_queue']},default=str)

try:
    from langchain_core.tools import tool
    analyze_posture = tool(analyze_posture)
    category_scores = tool(category_scores)
    remediation_queue = tool(remediation_queue)
except ImportError:
    pass

TOOLS = [analyze_posture, category_scores, remediation_queue]
