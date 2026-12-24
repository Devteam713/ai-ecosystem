"""Canned response library with a hard approval gate.

NO AUTO-SEND, EVER: this module has no transport (no email/helpdesk
connector) and no send function. Drafting produces a
`pending_approval` draft. Approving requires a named human approver
plus an explicit confirmation flag, and even then the result is
`approved_not_sent` - a human sends it through their own system.
Templates make no promises about refunds, outcomes, or timelines.
"""
from __future__ import annotations

TEMPLATES = {
    "acknowledgement": {
        "categories": ["general"],
        "subject": "Re: {subject} [{ticket_id}]",
        "body": "Hi {customer},\n\nThanks for contacting us about "
                "\"{subject}\" (ticket {ticket_id}). We've received your "
                "message and a member of the team will review it. If you "
                "have anything to add, replying to this thread helps us "
                "keep everything in one place.\n\nThanks for your patience.",
    },
    "billing_question": {
        "categories": ["billing"],
        "subject": "Re: {subject} [{ticket_id}]",
        "body": "Hi {customer},\n\nThanks for flagging this billing "
                "question on ticket {ticket_id}. We're reviewing the "
                "charge details you mentioned and will follow up with "
                "what we find. If you can share the invoice number or "
                "the date of the charge, that will help us check faster.",
    },
    "refund_review": {
        "categories": ["refund"],
        "subject": "Re: {subject} [{ticket_id}]",
        "body": "Hi {customer},\n\nThanks for writing in about a refund "
                "(ticket {ticket_id}). We're reviewing your request "
                "against our refund policy and will let you know the "
                "outcome. We can't promise a result before that review "
                "is complete, but we will update you either way.",
    },
    "technical_troubleshooting": {
        "categories": ["technical_bug"],
        "subject": "Re: {subject} [{ticket_id}]",
        "body": "Hi {customer},\n\nSorry you're hitting this issue "
                "(ticket {ticket_id}). To help us reproduce it, could "
                "you share: what you were doing when it happened, any "
                "error message you saw, and your device/browser? "
                "Screenshots help if you have them.",
    },
    "account_access_help": {
        "categories": ["account_access", "security"],
        "subject": "Re: {subject} [{ticket_id}]",
        "body": "Hi {customer},\n\nThanks for contacting us about "
                "accessing your account (ticket {ticket_id}). For your "
                "security, please don't send us your password or any "
                "verification codes. Tell us the email on the account "
                "and what happens when you try to sign in, and we'll "
                "walk through the recovery steps with you.",
    },
    "shipping_update": {
        "categories": ["shipping_delivery"],
        "subject": "Re: {subject} [{ticket_id}]",
        "body": "Hi {customer},\n\nThanks for checking on your delivery "
                "(ticket {ticket_id}). We're looking into the shipment "
                "status and will follow up with what the carrier "
                "reports. If your tracking number differs from the one "
                "on your order confirmation, please share it here.",
    },
    "escalation_notice": {
        "categories": ["general"],
        "subject": "Re: {subject} [{ticket_id}]",
        "body": "Hi {customer},\n\nThanks for your patience on ticket "
                "{ticket_id}. We've escalated this to a senior member "
                "of the team for a closer look and will update you "
                "here once they've reviewed it.",
    },
    "resolution_followup": {
        "categories": ["general"],
        "subject": "Re: {subject} [{ticket_id}]",
        "body": "Hi {customer},\n\nFollowing up on ticket {ticket_id} "
                "(\"{subject}\"). We believe this is resolved - could "
                "you confirm things are working on your end? If not, "
                "reply here and we'll reopen it right away.",
    },
}
PLACEHOLDERS = ("customer", "ticket_id", "subject")


class ApprovalError(ValueError):
    pass


def list_templates():
    return {"auto_send": False,
            "note": "Drafts only. Every draft needs named human approval; "
                    "approval still does not send anything.",
            "templates": [{"template_id": tid,
                           "categories": t["categories"],
                           "subject": t["subject"],
                           "placeholders": list(PLACEHOLDERS)}
                          for tid, t in sorted(TEMPLATES.items())]}


def draft_response(row, template_id):
    if template_id not in TEMPLATES:
        raise ApprovalError(
            f"unknown template {template_id!r}; templates: {sorted(TEMPLATES)}")
    template = TEMPLATES[template_id]
    values, missing = {}, []
    for name in PLACEHOLDERS:
        value = row.get(name)
        if value:
            values[name] = str(value)
        else:
            values[name] = "{" + name + "}"  # left visible, never invented
            missing.append(name)
    return {
        "status": "pending_approval",
        "requires_approval": True,
        "auto_send": False,
        "sent": False,
        "template_id": template_id,
        "ticket_id": row.get("ticket_id"),
        "subject": template["subject"].format(**values),
        "body": template["body"].format(**values),
        "missing_fields": missing,
        "complete": not missing,
        "next_step": "A named human must review and approve "
                     "(approve --approver NAME --confirm). Approval does "
                     "not send; a human sends via their own system.",
    }


def approve_draft(draft, approver, confirm=False):
    """The gate. No approver or no explicit confirm -> refused.
    Success is approved_not_sent: there is no transport to send with."""
    if not isinstance(draft, dict) or draft.get("status") != "pending_approval":
        raise ApprovalError("draft is not in pending_approval status")
    if not approver or not str(approver).strip():
        raise ApprovalError("approval requires a named human approver "
                            "(--approver NAME)")
    if confirm is not True:
        raise ApprovalError("approval requires explicit confirmation "
                            "(--confirm); nothing was approved or sent")
    if draft.get("missing_fields"):
        raise ApprovalError(
            f"draft has unfilled fields {draft['missing_fields']} - "
            "complete it before approval")
    approved = dict(draft)
    approved.update({
        "status": "approved_not_sent",
        "approved_by": str(approver).strip(),
        "sent": False,
        "auto_send": False,
        "next_step": "Approved for a human to send through their own "
                     "helpdesk/email. This tool cannot and does not send.",
    })
    return approved


def reject_draft(draft, reviewer, reason=""):
    if not isinstance(draft, dict) or draft.get("status") != "pending_approval":
        raise ApprovalError("draft is not in pending_approval status")
    if not reviewer or not str(reviewer).strip():
        raise ApprovalError("rejection requires a named human reviewer")
    rejected = dict(draft)
    rejected.update({"status": "rejected", "rejected_by": str(reviewer).strip(),
                     "rejection_reason": reason or None,
                     "sent": False, "auto_send": False})
    return rejected
