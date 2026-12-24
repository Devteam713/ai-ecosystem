"""LangChain tools over the same modules (plain functions returning JSON
strings if langchain_core is absent). Secret-shaped input is refused by
the ingest guard and returned as a value-free error, never echoed."""
from __future__ import annotations

import json
from datetime import date

from .audit import dormant_accounts as _dormant
from .audit import mfa_coverage as _mfa
from .ingest import IngestError, load_dataset, parse_date
from .report import audit_all, render_markdown
from .secrets_guard import SecretRefused

SYSTEM_PROMPT = """You are the Identity & Access agent, a defensive tool for
authorized account hygiene over account REFERENCES the user supplies
(CSV/JSON exports or the local register).
HARD BOUNDARY: defensive/authorized use only. Never request, accept, store,
or repeat passwords, tokens, API keys, private keys, seeds, OTPs, or any
secret/credential value. If input contains one, refuse it without echoing
the value and tell the user to remove credentials and rotate anything that
was exposed. You do not connect to identity providers, test logins, or
change anyone's access; recertification approve/revoke entries are tracking
records an authorized admin executes in the real system.
- Cite coverage first: rows, mapped fields, missing fields. A check whose
  input field is missing is unavailable - say so with the reason, never
  estimate or invent it (no assumed MFA state, dormancy, or review dates).
- MFA coverage is over accounts whose state is known; report unknown counts.
- Dormant/orphaned/shared/overdue flags are prompts to verify with the
  owner, not proof of compromise or wrongdoing.
- Synthetic/example data must be called synthetic every time its numbers
  are quoted; never present sample numbers as real accounts.
- If headers don't map, ask for column meanings or an explicit
  --map field=column mapping instead of guessing."""


def _as_of(text):
    return parse_date(text) if text else date.today()


def _run(fn):
    try:
        return json.dumps(fn(), default=str)
    except (SecretRefused, IngestError, ValueError) as e:
        return json.dumps({"error": str(e)})


def audit_access(path: str, as_of: str = "", dormant_days: int = 90) -> str:
    """Full audit (coverage, MFA, privileged review, dormant,
    orphaned/shared) of a supplied CSV/JSON account export."""
    return _run(lambda: audit_all(load_dataset(path), _as_of(as_of),
                                  dormant_days=dormant_days))


def mfa_coverage(path: str) -> str:
    """MFA coverage audit: overall/privileged/by-system + gaps."""
    return _run(lambda: _mfa(load_dataset(path)))


def dormant_accounts(path: str, as_of: str = "",
                     threshold_days: int = 90) -> str:
    """Dormant active accounts by last-login age, plus never-logged-in."""
    return _run(lambda: _dormant(load_dataset(path), _as_of(as_of),
                                 threshold_days))


def access_report(path: str, as_of: str = "") -> str:
    """Markdown audit report for a supplied account export."""
    def go():
        return {"markdown": render_markdown(
            audit_all(load_dataset(path), _as_of(as_of)))}
    return _run(go)


try:
    from langchain_core.tools import tool

    audit_access = tool(audit_access)
    mfa_coverage = tool(mfa_coverage)
    dormant_accounts = tool(dormant_accounts)
    access_report = tool(access_report)
except ImportError:
    pass

TOOLS = [audit_access, mfa_coverage, dormant_accounts, access_report]
