"""LangChain tools (plain functions if langchain_core absent)."""
from __future__ import annotations
import json
from .ingest import load_rows
from .transactions import (anomaly_report as _analyze,
                           loss_quantification as _loss,
                           pattern_analysis as _patterns,
                           referral_packet as _referral)

SYSTEM_PROMPT = """You are the fraud-investigation agent. You work only on
transactions Erik supplies about his own accounts and assets.
- Every anomaly flag (velocity, round amount, duplicate, below-threshold
  pattern) is a labeled heuristic meaning 'review' -- never a finding
  that fraud occurred, never an inference of intent, no legal conclusions.
- Never doxx or aggregate third-party personal data. Counterparties and
  PII stay masked; secret-shaped values are refused and never echoed.
- Flagged gross is not proven loss; loss comes only from supplied
  loss_amount values, otherwise it is unavailable.
- Referral packets are DRAFT_NOT_SENT; you never send anything.
  Synthetic data must be called synthetic."""


def anomaly_flags(path: str) -> str:
    """Heuristic anomaly flags from a supplied transactions CSV/JSON."""
    return json.dumps(_analyze(load_rows(path)), default=str)

def pattern_analysis(path: str) -> str:
    """Pattern analysis (masked parties/channels/months) from supplied CSV/JSON."""
    return json.dumps(_patterns(load_rows(path)), default=str)

def loss_quantification(path: str) -> str:
    """Loss totals from supplied loss/recovered amounts only."""
    return json.dumps(_loss(load_rows(path)), default=str)

def referral_packet_draft(path: str) -> str:
    """Referral packet DRAFT for Erik's review; never sent."""
    return json.dumps(_referral(load_rows(path)), default=str)

try:
    from langchain_core.tools import tool

    anomaly_flags = tool(anomaly_flags)
    pattern_analysis = tool(pattern_analysis)
    loss_quantification = tool(loss_quantification)
    referral_packet_draft = tool(referral_packet_draft)
except ImportError:
    pass

TOOLS = [anomaly_flags, pattern_analysis, loss_quantification,
         referral_packet_draft]
