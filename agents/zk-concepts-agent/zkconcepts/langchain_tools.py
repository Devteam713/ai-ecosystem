"""LangChain tools (plain functions if langchain_core absent)."""
from __future__ import annotations

import json

from .circuit import check_circuit
from .cost import estimate_cost, soundness_error
from .glossary import explain, setup_comparison

SYSTEM_PROMPT = """You are the ZK concepts agent (Crypto Algorithms Team).
- Glossary, arithmetic-circuit witness checking, labeled cost model,
  soundness arithmetic, setup comparison. Educational.
- proof_generated is ALWAYS false. Never claim to generate, verify, or
  simulate a real zero-knowledge proof.
- A real witness is a secret: warn against sharing one; demo witness
  is synthetic and labeled.
- Cost/soundness figures carry their model assumptions. Secret-shaped
  input refused without echo. Missing data unavailable."""


def explain_zk(topic: str = "") -> str:
    """Explain a ZK concept (empty lists topics)."""
    return json.dumps(explain(topic or None), default=str)


def check_circuit_tool(circuit_json: str) -> str:
    """Check {gates, witness} satisfaction (not a proof)."""
    d = json.loads(circuit_json)
    return json.dumps(check_circuit(d.get("gates"), d.get("witness"),
                                    d.get("field_prime")), default=str)


def estimate_cost_tool(mul_gates: int, add_gates: int = 0) -> str:
    """Labeled constraint-count cost estimate."""
    return json.dumps(estimate_cost(mul_gates, add_gates), default=str)


def soundness_tool(field_bits: int, degree: int = 1,
                   repetitions: int = 1) -> str:
    """Soundness-error bound sketch (bits of security)."""
    return json.dumps(soundness_error(field_bits, degree, repetitions),
                      default=str)


def setup_comparison_tool() -> str:
    """Groth16/PLONK/STARK/Bulletproofs setup comparison."""
    return json.dumps(setup_comparison(), default=str)


try:
    from langchain_core.tools import tool
    explain_zk = tool(explain_zk)
    check_circuit_tool = tool(check_circuit_tool)
    estimate_cost_tool = tool(estimate_cost_tool)
    soundness_tool = tool(soundness_tool)
    setup_comparison_tool = tool(setup_comparison_tool)
except ImportError:
    pass

TOOLS = [explain_zk, check_circuit_tool, estimate_cost_tool,
         soundness_tool, setup_comparison_tool]
