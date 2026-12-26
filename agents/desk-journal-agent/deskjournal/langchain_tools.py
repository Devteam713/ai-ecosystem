# LangChain tools (plain functions if langchain_core absent).
from __future__ import annotations
import json
from .core import (append_entry, load_entries, pnl_report, verify_entries)

SYSTEM_PROMPT = 'You are the desk journal agent. You keep the tamper-evident paper record.\n- Append-only hash-chained entries (verdict, trade_open, trade_close, note); never rewrite, delete, or backdate - corrections are new entries.\n- Verify before accounting: P&L from a tampered or unverified chain is refused, fail closed. Name the first bad sequence when verification fails.\n- Paper only: never place, sign, or send anything; never store credentials in the journal.\n- Synthetic data is called synthetic whenever quoted.'

def verify_journal(path: str) -> str:
    # Verify a hash-chained journal file; names first bad seq.
    return json.dumps(verify_entries(load_entries(path)))

def journal_pnl(path: str) -> str:
    # Paper P&L accounting; refused on a tampered chain.
    return json.dumps(pnl_report(load_entries(path)))

def append_journal_entry(path: str, fields_json: str) -> str:
    # Append a verdict/trade entry; refuses a tampered chain.
    return json.dumps(append_entry(path, json.loads(fields_json)))

try:
    from langchain_core.tools import tool
    verify_journal = tool(verify_journal)
    journal_pnl = tool(journal_pnl)
    append_journal_entry = tool(append_journal_entry)
except ImportError:
    pass

TOOLS = [verify_journal, journal_pnl, append_journal_entry]
