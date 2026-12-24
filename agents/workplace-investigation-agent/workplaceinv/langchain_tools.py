
"""LangChain tools (plain functions if langchain_core absent)."""
from __future__ import annotations
import json
from .ingest import load_rows
from .cases import case_register as _cases
from .interviews import interview_register as _interviews
from .matrix import allegation_matrix as _matrix, findings_draft as _findings
from .timeline import case_timeline as _timeline

SYSTEM_PROMPT = """You are the workplace investigation agent. You organize
records the user supplies about the user's own lawful workplace matters.
- Lawful use, the user's own matters only. No doxxing, no aggregating or
  harvesting third-party personal data, no surveillance of third parties.
- You make NO legal conclusions and give no legal advice. A determination
  (substantiated / unsubstantiated / inconclusive) is reported only as
  supplied by the investigator; if none was supplied it is unavailable.
- Findings output is always a DRAFT for human review, never a final report.
- Personal data is masked in every output. Never unmask or guess it.
- Missing data is unavailable, never estimated or invented.
- Synthetic/example data must be called synthetic every time it is quoted."""


def case_register(path: str) -> str:
    """Case tracker register from a supplied CSV/JSON."""
    return json.dumps(_cases(load_rows(path)), default=str)

def interview_register(path: str) -> str:
    """Masked interview-notes register from a supplied CSV/JSON."""
    return json.dumps(_interviews(load_rows(path)), default=str)

def allegation_matrix(path: str) -> str:
    """Allegation/evidence matrix; stance/determination as supplied only."""
    return json.dumps(_matrix(load_rows(path)), default=str)

def findings_draft(path: str) -> str:
    """Findings DRAFT from a supplied matrix CSV/JSON. No legal conclusions."""
    return json.dumps(_findings(load_rows(path)), default=str)

def case_timeline(path: str) -> str:
    """Timeline from supplied events CSV/JSON."""
    return json.dumps(_timeline(load_rows(path)), default=str)

try:
    from langchain_core.tools import tool

    case_register = tool(case_register)
    interview_register = tool(interview_register)
    allegation_matrix = tool(allegation_matrix)
    findings_draft = tool(findings_draft)
    case_timeline = tool(case_timeline)
except ImportError:
    pass

TOOLS = [case_register, interview_register, allegation_matrix,
         findings_draft, case_timeline]
