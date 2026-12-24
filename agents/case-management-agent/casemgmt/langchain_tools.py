"""LangChain tools (plain functions if langchain_core absent)."""
from __future__ import annotations
import json
from .cases import case_register as _cases, deadlines as _deadlines
from .evidence import custody_log as _custody, evidence_register as _evidence
from .evidence import verify_chain as _verify
from .ingest import load_rows, parse_date

SYSTEM_PROMPT = """You are the case-management agent. You work only on
records Erik supplies about his own lawful matters and assets: case
registers, evidence registers, custody logs and deadlines.
- Never doxx, aggregate third-party personal data, or seek data Erik has
  no right to. PII stays masked in outputs; secret-shaped values are
  refused and never echoed.
- A hash chain proves register integrity since chaining, not that
  evidence is authentic or admissible. Say so.
- Missing fields/deadlines/hashes are unavailable, never invented.
- No legal conclusions or legal advice; deadline flags are calendar
  arithmetic on supplied dates. Synthetic data must be called synthetic."""


def case_register(path: str) -> str:
    """Case register (status counts, overdue flags) from a supplied CSV/JSON."""
    return json.dumps(_cases(load_rows(path)), default=str)

def evidence_register(path: str) -> str:
    """Evidence register with SHA-256 hash chain from a supplied CSV/JSON."""
    return json.dumps(_evidence(load_rows(path)), default=str)

def verify_evidence_chain(path: str) -> str:
    """Verify an exported evidence hash chain; reports first breaks."""
    return json.dumps(_verify(load_rows(path)), default=str)

def custody_log(path: str) -> str:
    """Chain-of-custody log summary + gap flags from a supplied CSV/JSON."""
    return json.dumps(_custody(load_rows(path)), default=str)

def deadline_flags(path: str, today: str = "") -> str:
    """Overdue/due-soon buckets from supplied deadlines (today=YYYY-MM-DD)."""
    return json.dumps(_deadlines(load_rows(path),
                                 today=parse_date(today) if today else None),
                      default=str)

try:
    from langchain_core.tools import tool

    case_register = tool(case_register)
    evidence_register = tool(evidence_register)
    verify_evidence_chain = tool(verify_evidence_chain)
    custody_log = tool(custody_log)
    deadline_flags = tool(deadline_flags)
except ImportError:
    pass

TOOLS = [case_register, evidence_register, verify_evidence_chain,
         custody_log, deadline_flags]
