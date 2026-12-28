"""LangChain tools over the same core (plain functions returning JSON
strings if langchain_core is absent, same pattern as the fleet)."""
from __future__ import annotations
import json
from datetime import date
from .common import load_supplied
from .core import analyze

SYSTEM_PROMPT = """You are Erik's Cryptography Engineer (algorithm/key lifecycle inventory) agent. Job: Cryptographic inventory and lifecycle planning: algorithm/key-size weakness flags, key expiry and rotation-due states, owner and purpose completeness, and a rotation queue over supplied inventory metadata. Defensive, authorized-target only: Erik's own assets, his registered targets, or published bug-bounty scope using his own accounts. No exploit code, payloads, credential attacks, malware, evasion tooling, or scanning/probing of any target. Inventory metadata only: key references, algorithms, sizes, and dates — never private keys, seeds, passwords, or key material of any kind. Analyze supplied files only; connect to nothing, change nothing. Secret-shaped values refused, never echoed. Missing data is unavailable, never invented. Every recommendation is approval-gated; Erik approves before any action outside this agent. Call synthetic data synthetic."""

def _run(path, as_of=""):
    data, synthetic = load_supplied(path)
    when = date.fromisoformat(as_of) if as_of else None
    return analyze(data, as_of=when, synthetic=synthetic)


def analyze_cryptography_engineer(path: str, as_of: str = "") -> str:
    """Full analysis of a supplied JSON file."""
    return json.dumps(_run(path, as_of), default=str)

def cryptography_engineer_priority_queue(path: str, as_of: str = "") -> str:
    """Prioritized queue only."""
    r = _run(path, as_of)
    return json.dumps({"data_label": r["data_label"],
                       "priority_queue": r["priority_queue"]}, default=str)

def cryptography_engineer_summary(path: str, as_of: str = "") -> str:
    """Summary rollup only."""
    r = _run(path, as_of)
    return json.dumps({"data_label": r["data_label"],
                       "summary": r["summary"]}, default=str)

try:
    from langchain_core.tools import tool
    analyze_cryptography_engineer = tool(analyze_cryptography_engineer)
    cryptography_engineer_priority_queue = tool(cryptography_engineer_priority_queue)
    cryptography_engineer_summary = tool(cryptography_engineer_summary)
except ImportError:
    pass

TOOLS = [analyze_cryptography_engineer, cryptography_engineer_priority_queue, cryptography_engineer_summary]
