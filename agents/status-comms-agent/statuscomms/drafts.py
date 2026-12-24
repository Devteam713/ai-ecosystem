"""Status-page update DRAFTS: investigating / identified / monitoring /
resolved, built only from supplied fields. Approval gate: posted is
ALWAYS False (this tool has no posting feature at all); ready_to_post is
True only with a named approver AND explicit approved:true supplied.
Without a named approver a draft can never be ready."""
from __future__ import annotations
from .ingest import get, as_list, parse_datetime, text, IngestError

STATUSES = ("investigating", "identified", "monitoring", "resolved")
HEADLINES = {
    "investigating": "We are investigating reports of an issue affecting {services}.",
    "identified": "We have identified the cause of the issue affecting {services} and are working on a fix.",
    "monitoring": "A fix has been applied for the issue affecting {services}; we are monitoring to confirm recovery.",
    "resolved": "The issue affecting {services} has been resolved.",
}

def _services(data):
    raw = get(data, "services", "affected_services", "service", "components")
    names = []
    for s in as_list(raw):
        name = text(get(s, "name", "service")) if isinstance(s, dict) else text(s)
        if name:
            names.append(name)
    return names

def status_draft(data, approver=None, status=None):
    st = str(status or get(data, "status", "state") or "").strip().lower()
    if st not in STATUSES:
        raise IngestError(f"status must be one of {list(STATUSES)}; got {st!r} "
                          "(unavailable/invalid status is not guessed)")
    title = text(get(data, "title", "incident", "summary"))
    services = _services(data)
    message = text(get(data, "message", "update", "details", "body"))
    impact = text(get(data, "impact", "customer_impact"))
    next_update = parse_datetime(get(data, "next_update_at", "next_update"))
    named_approver = text(approver) or text(get(data, "approver", "approved_by"))
    approved_flag = get(data, "approved") is True
    warnings = []
    if not services:
        warnings.append("affected services unavailable (not supplied)")
    if not message:
        warnings.append("update message unavailable (not supplied); headline only")
    if st != "resolved" and not next_update:
        warnings.append("next_update_at unavailable; cadence cannot be tracked")
    if not named_approver:
        warnings.append("no named approver; draft is NOT ready to post")
    elif not approved_flag:
        warnings.append("approver named but approved:true not supplied; not ready")
    svc_label = ", ".join(services) if services else "the affected service (unavailable)"
    body_lines = [HEADLINES[st].format(services=svc_label)]
    if message:
        body_lines.append(message)
    if impact:
        body_lines.append(f"Customer impact: {impact}")
    if st != "resolved":
        body_lines.append("Next update: " + (next_update.isoformat()
                          if next_update else "unavailable"))
    return {
        "basis": "supplied incident data only; no telemetry fetched or invented",
        "draft": True,
        "posted": False,
        "ready_to_post": bool(named_approver and approved_flag),
        "approval": {"approver": named_approver,
                     "approved": approved_flag,
                     "required": True,
                     "note": "named approver + explicit approval required; "
                             "this tool never posts or sends"},
        "status": st,
        "title": title or "unavailable",
        "services": services if services else "unavailable",
        "headline": HEADLINES[st].format(services=svc_label),
        "body": "\n\n".join(body_lines),
        "customer_impact": impact or "unavailable",
        "next_update_at": next_update.isoformat() if next_update else "unavailable",
        "warnings": warnings,
    }
