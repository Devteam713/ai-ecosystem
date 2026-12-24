"""LangChain tools (plain JSON-string functions if langchain_core absent)."""
from __future__ import annotations
import json
from . import core as _c
SYSTEM_PROMPT = "You are the Partnerships/BD agent: partner register, BD deal\npipeline, referral/commission tracking, co-marketing tasks, agreement\nrenewal alerts, and partner scorecards — all from SUPPLIED records.\n- Missing values/dates/rates are unavailable, never invented; state counts.\n- Weighted pipeline uses supplied probabilities or the stated defaults;\n  it is arithmetic on supplied data, not a forecast guarantee.\n- Synthetic data must be called synthetic.\n- Never contact a partner, sign/renew/terminate an agreement, promise\n  commission terms, publish co-marketing, or pay a commission without\n  Erik's explicit approval naming the exact action, partner, and amount.\n  Drafts and tracking only until then."
def bd_partners(path: str, type: str = "", status: str = "") -> str:
    """Partner register with type/status filters."""
    b=_c.load_book(path); return json.dumps(_c.partner_register(b["partners"], type or None, status or None))
def bd_pipeline(path: str) -> str:
    """Deal pipeline by stage with weighted value; missing values named."""
    return json.dumps(_c.pipeline(_c.load_book(path)["deals"]))
def bd_referrals(path: str) -> str:
    """Referral conversion and commission due/paid/outstanding per partner."""
    return json.dumps(_c.referrals_summary(_c.load_book(path)["referrals"]))
def bd_renewals(path: str, within_days: int = 90, as_of: str = "") -> str:
    """Agreement expiry alerts; missing end dates named."""
    return json.dumps(_c.agreement_alerts(_c.load_book(path)["partners"], within_days, as_of or None))
def bd_scorecards(path: str) -> str:
    """Partner scorecards from supplied deals/referrals/co-marketing."""
    b=_c.load_book(path); return json.dumps([_c.partner_scorecard(p,b["deals"],b["referrals"],b["comarketing"]) for p in b["partners"]])
try:
    from langchain_core.tools import tool
    bd_partners = tool(bd_partners); bd_pipeline = tool(bd_pipeline); bd_referrals = tool(bd_referrals); bd_renewals = tool(bd_renewals); bd_scorecards = tool(bd_scorecards)
except ImportError:
    pass
TOOLS = [bd_partners, bd_pipeline, bd_referrals, bd_renewals, bd_scorecards]
