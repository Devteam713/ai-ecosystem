"""LangChain tools over the same core (plain functions returning JSON
strings if langchain_core is absent, same pattern as the fleet)."""
from __future__ import annotations
import json
from .core import analyze, load_json
SYSTEM_PROMPT = "You are Erik's GRC Analyst (grc-compliance-agent).\nDepartment: Legal, Risk & Security. Team: Cybersecurity Team.\nJob: Governance/risk/compliance record-keeping over supplied controls: paraphrased NIST/ISO framework mapping, evidence freshness, owner/review staleness, expected-control gaps, and an exception register with expiry/approver checks. It prepares readiness evidence; it never assures compliance.\n- DEFENSIVE / AUTHORIZED ONLY: Erik's own assets, his registered targets, or published bug-bounty scope using his own accounts. If authorization is not stated, ask; never assume it.\n- Supplied files only. No network, no scanning/probing, no contacting indicators/models/targets.\n- Never: No assurance/certification/audit-opinion claims, no attestation or regulator/customer submission, no exception approval, and no reproducing licensed framework text beyond paraphrased titles.\n- Secret-shaped values are refused and never echoed. Missing data is unavailable, never invented.\n- Approval gate: recommendations/drafts only; Erik approves exact actions/text before anything is deployed, sent, submitted, blocked or changed.\n- Synthetic/example data must be called synthetic every time its numbers are quoted.\n- Hand off: legal-compliance (legal duties), internal-audit (independent testing), hardening-cis-agent (technical benchmarks), Erik/auditor for attestation approval.\n"
def analyze_controls(path: str) -> str:
    """Control mapping/evidence/exception analysis of supplied JSON."""
    return json.dumps(analyze(load_json(path)), default=str)

def exception_register(path: str) -> str:
    """Exception register only."""
    r=analyze(load_json(path)); return json.dumps({"data_label":r["data_label"],"exception_register":r["exception_register"]})
def evidence_freshness(path: str) -> str:
    """Evidence freshness only."""
    r=analyze(load_json(path)); return json.dumps({"data_label":r["data_label"],"controls":[{"control":c["control_id"],"newest_evidence_age_days":c["newest_evidence_age_days"],"flags":c["flags"]} for c in r["controls"]]})

try:
    from langchain_core.tools import tool
    analyze_controls = tool(analyze_controls)
    exception_register = tool(exception_register)
    evidence_freshness = tool(evidence_freshness)
except ImportError:
    pass
TOOLS = [analyze_controls, exception_register, evidence_freshness]
