"""LangChain tools (plain functions if langchain_core absent)."""
from __future__ import annotations
import json
from .ingest import load_rows
from .core import register as _reg, commissions as _comm, payout_batch as _pay, fraud_flags as _fraud
from .program import program_summary as _program

SYSTEM_PROMPT = """You are the referral/affiliate agent. You track referral and
affiliate programs over data the user supplies (CSV/JSON): partner
register, commission calculation, payout batches and fraud flags.
- Payouts are approval-gated and NEVER sent by this tool. Without a named
  human approver a batch stays pending_approval; even approved, payment
  happens manually outside this tool. Never claim money was paid.
- Commissions are computed only from supplied amounts/rates and eligible
  statuses; missing amounts are unavailable, never invented.
- Fraud flags are heuristics for human review, not proof of fraud.
  Identity fields (email/device/IP) are always shown masked.
- Synthetic/example data must be called synthetic every time its numbers
  are quoted."""


def program_tracker(path: str) -> str:
    """Program config tracker from a supplied JSON file."""
    return json.dumps(_program(path), default=str)

def referral_register(path: str) -> str:
    """Partner/referral register; identity fields masked."""
    return json.dumps(_reg(load_rows(path)), default=str)

def commission_report(path: str, rate: float = 0.0) -> str:
    """Commissions from supplied amounts; rate 0 = use row rates only."""
    return json.dumps(_comm(load_rows(path),
                            default_rate=rate or None), default=str)

def payout_batch(path: str, rate: float = 0.0, approved_by: str = "") -> str:
    """Payout batch, approval-gated. NEVER sends payment."""
    return json.dumps(_pay(load_rows(path), default_rate=rate or None,
                           approved_by=approved_by or None), default=str)

def fraud_flags(path: str, velocity_per_day: int = 10) -> str:
    """Fraud heuristic flags for human review; identities masked."""
    return json.dumps(_fraud(load_rows(path),
                             velocity_per_day=velocity_per_day), default=str)

try:
    from langchain_core.tools import tool

    program_tracker = tool(program_tracker)
    referral_register = tool(referral_register)
    commission_report = tool(commission_report)
    payout_batch = tool(payout_batch)
    fraud_flags = tool(fraud_flags)
except ImportError:
    pass

TOOLS = [program_tracker, referral_register, commission_report, payout_batch, fraud_flags]
