
"""Winback campaign DRAFTS. Approval-gated; this module cannot send
anything and says so in every output."""
from __future__ import annotations
from .core import lifecycle

TEMPLATES = {
    "at_risk": {
        "subject": "We miss you - here's what's new",
        "body": "Hi {{first_name}},\n\nIt's been a while since your last "
                "visit. Here's what's changed since: {{whats_new}}.\n\n"
                "Come back and take a look: {{link}}\n\n"
                "- {{sender_name}}"},
    "dormant": {
        "subject": "Still interested? A reason to come back",
        "body": "Hi {{first_name}},\n\nWe haven't seen you in a while, so "
                "we wanted to check in. If you're still interested, "
                "{{offer}} is waiting: {{link}}\n\n"
                "Not interested anymore? No hard feelings - "
                "{{unsubscribe_link}}\n\n- {{sender_name}}"},
    "new": {
        "subject": "Getting started: your first steps",
        "body": "Hi {{first_name}},\n\nWelcome aboard. The fastest way to "
                "get value: {{first_step}}.\n\nQuestions? Reply to this "
                "email.\n\n- {{sender_name}}"},
}

def winback_drafts(ds, segment="dormant", as_of=None, approved_by=None):
    if segment not in TEMPLATES:
        raise ValueError(f"no draft template for segment {segment!r}; "
                         f"choose from {sorted(TEMPLATES)}")
    life = lifecycle(ds, as_of=as_of)
    if not life.get("available"):
        return life
    audience = life["segments"][segment]["customers"]
    approved = bool(approved_by and str(approved_by).strip())
    return {
        "segment": segment, "as_of": life["as_of"],
        "audience_count": len(audience),
        "audience_customer_ids": [c["customer_id"] for c in audience],
        "draft": TEMPLATES[segment],
        "placeholders_to_fill": ["first_name", "whats_new/offer/first_step",
                                 "link", "sender_name", "unsubscribe_link"],
        "status": ("approved_for_manual_send" if approved
                   else "draft_pending_approval"),
        "approved_by": approved_by if approved else None,
        "approval_gate": "A named human approver (--approved-by) is "
                         "required before this draft may be used. Even "
                         "then, sending happens manually outside this tool.",
        "sent": False,
        "note": "DRAFT ONLY. This tool has no email/SMS/push sending "
                "capability and nothing was sent."}
