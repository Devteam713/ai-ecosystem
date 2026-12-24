"""Stakeholder update DRAFTS from supplied facts. Approval-gated: a draft is
never sent by this agent (sent=false always); a human approves and sends."""
from __future__ import annotations
from .ingest import coverage, get, unavailable
from .severity import classify, _impact

def _fact(v, label):
    return str(v) if v not in (None, "") else f"[unavailable: {label} not supplied]"

def draft_update(ds, audience="stakeholders"):
    data = ds["data"]
    severity, _ = classify(_impact(data))
    if get(data, "severity"):
        severity = str(get(data, "severity")).upper()
    title = _fact(get(data, "title", "summary"), "title")
    service = _fact(get(data, "service"), "service")
    status = _fact(get(data, "status"), "status")
    impact_summary = _fact(get(data, "impact_summary", "impact_description"),
                           "impact_summary")
    current_action = _fact(get(data, "current_action", "mitigation"),
                           "current_action")
    next_update = _fact(get(data, "next_update_at", "next_update"),
                        "next_update_at")
    known = data.get("known") if isinstance(data.get("known"), list) else []
    unknown = data.get("unknown") if isinstance(data.get("unknown"), list) else []
    lines = [
        f"[{severity or 'SEVERITY UNAVAILABLE'}] {title}",
        f"Audience: {audience} (DRAFT - not sent, approval required)",
        f"Service: {service}",
        f"Status: {status}",
        f"Impact: {impact_summary}",
        f"What we are doing: {current_action}",
    ]
    if known:
        lines.append("Known: " + "; ".join(str(k) for k in known))
    else:
        lines.append("Known: [unavailable: known facts not supplied]")
    if unknown:
        lines.append("Not yet known: " + "; ".join(str(u) for u in unknown))
    lines.append(f"Next update: {next_update}")
    return {
        "coverage": coverage(ds),
        "basis": "draft assembled only from supplied facts; missing facts are "
                 "marked [unavailable: ...], never invented",
        "audience": audience,
        "severity": severity or unavailable(
            "severity not supplied and no impact fields to derive it"),
        "draft_text": "\n".join(lines),
        "sent": False,
        "approval_required": True,
        "approval_status": "pending_human_approval",
        "note": "This agent never sends stakeholder updates. A human reviews, "
                "approves, and sends through their own channel.",
    }
