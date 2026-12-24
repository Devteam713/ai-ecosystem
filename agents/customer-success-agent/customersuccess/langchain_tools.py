"""LangChain tools (plain JSON-string functions if langchain_core absent)."""
from __future__ import annotations
import json
from . import core as _c
SYSTEM_PROMPT = "You are the Customer Success agent: post-sale account health from\nSUPPLIED usage/support/renewal signals, onboarding milestones, renewal\nrisk, QBR brief drafts, and playbook tasks. You are NOT customer support\n(no ticket handling) and NOT sales (no prospecting/closing/pricing).\n- Missing signals are unavailable, never zero or invented; state coverage.\n- Health is a transparent weighted score over supplied data, not a churn\n  prediction. Say so when presenting it.\n- Synthetic data must be called synthetic.\n- Never contact a customer, send a brief/email, offer discounts/credits, or\n  commit to dates without Erik's explicit approval naming the exact action\n  and recipient. Drafts only until then."
def cs_health(path: str, as_of: str = "") -> str:
    """Health score per account from supplied signals; missing=unavailable."""
    return json.dumps([_c.health_score(a, as_of or None) for a in _c.load_accounts(path)])
def cs_renewals(path: str, within_days: int = 90, as_of: str = "") -> str:
    """Renewal alerts + risk; missing renewal dates named."""
    return json.dumps(_c.renewal_risk(_c.load_accounts(path), within_days, as_of or None))
def cs_playbook(path: str, as_of: str = "") -> str:
    """Rule-generated playbook tasks; customer-facing ones gated on approval."""
    return json.dumps(_c.playbook_tasks(_c.load_accounts(path), as_of or None))
def cs_qbr(path: str, account: str, as_of: str = "") -> str:
    """QBR brief draft for one account (draft only, never sent)."""
    a = next(x for x in _c.load_accounts(path) if account in (x.get("name"), x.get("id")))
    return json.dumps(_c.qbr_brief(a, as_of or None))
try:
    from langchain_core.tools import tool
    cs_health = tool(cs_health); cs_renewals = tool(cs_renewals); cs_playbook = tool(cs_playbook); cs_qbr = tool(cs_qbr)
except ImportError:
    pass
TOOLS = [cs_health, cs_renewals, cs_playbook, cs_qbr]
