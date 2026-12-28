"""Internal IT helpdesk triage over supplied ticket metadata.

Distinct from customer-support (external tickets): internal ticket
SLA/backlog triage and KB draft candidates. Handles no credentials,
accesses nothing, sends no replies; requester identity excluded."""
from __future__ import annotations
from datetime import date
from .common import (UNAVAILABLE, clean_rows, counts, coverage, num,
                     rows_from, text)
AGENT = "it-support-helpdesk-agent"
NEXT_ACTION = ("approval-gated: Erik/IT approves assignment, replies, "
               "and KB drafts outside this agent")
PRIORITY = {"critical": 40, "high": 25, "medium": 12, "low": 5}

def _finish(synthetic, as_of, raw, rows, refused, invalid, dupes, fields,
            summary, items_key, items, queue, boundary, limits):
    return {
        "agent": AGENT,
        "data_label": ("SYNTHETIC sample data - not Erik's real data"
                       if synthetic else "supplied data"),
        "boundary": boundary,
        "approval_required": True,
        "executed": False,
        "as_of": as_of.isoformat(),
        "coverage": {"rows_supplied": len(raw), "rows_accepted": len(rows),
                     "rows_refused_secret_shaped": refused,
                     "rows_invalid": invalid, "duplicates_skipped": dupes,
                     "fields": coverage(rows, fields)},
        "summary": summary,
        items_key: items,
        "priority_queue": queue,
        "honest_limits": limits,
    }

def _dedupe(rows, *id_names):
    seen, kept, dupes = set(), [], 0
    for r in rows:
        key = (text(r, *id_names) or "").lower()
        if key and key in seen:
            dupes += 1
            continue
        if key:
            seen.add(key)
        kept.append(r)
    return kept, dupes

def _queue(items, key="id"):
    return [{"id": i.get(key, UNAVAILABLE),
             "priority_score": i["priority_score"],
             "flags": i.get("flags", []),
             "next_action": NEXT_ACTION}
            for i in sorted((i for i in items if i["priority_score"] > 0),
                            key=lambda i: -i["priority_score"])]

def analyze(data, as_of=None, synthetic=False):
    as_of = as_of or date.today()
    raw = rows_from(data, ("tickets", "records", "data"))
    rows, refused, invalid = clean_rows(raw)
    rows, dupes = _dedupe(rows, "id", "ticket_id")
    fields = {"id": ("id",), "category": ("category",),
              "priority": ("priority",), "status": ("status",),
              "age_hours": ("age_hours",), "sla_hours": ("sla_hours",)}
    items = []
    for r in rows:
        status = (text(r, "status") or "").lower() or None
        category = (text(r, "category") or "").lower() or None
        prio = (text(r, "priority") or "").lower()
        sla = num(r.get("sla_hours"))
        elapsed = num(r.get("resolution_hours")) if status == "resolved" \
            else num(r.get("age_hours"))
        if sla is None or elapsed is None or sla <= 0:
            sla_state = "unavailable"
        elif elapsed > sla:
            sla_state = "breached"
        elif elapsed >= 0.8 * sla:
            sla_state = "at_risk"
        else:
            sla_state = "within"
        flags = []
        if sla_state == "breached":
            flags.append("sla_breached")
        elif sla_state == "at_risk":
            flags.append("sla_at_risk")
        elif sla_state == "unavailable":
            flags.append("sla_inputs_unavailable")
        if category == "account_access":
            flags.append("route_to_identity_process")
        age = num(r.get("age_hours"))
        priority = 0 if status == "resolved" else round(
            PRIORITY.get(prio, 12)
            + (50 if sla_state == "breached" else 0)
            + (20 if sla_state == "at_risk" else 0)
            + (10 if age is not None and age > 72 else 0), 2)
        items.append({
            "id": text(r, "id", "ticket_id") or UNAVAILABLE,
            "category": category or UNAVAILABLE,
            "priority": prio if prio in PRIORITY else UNAVAILABLE,
            "status": status or UNAVAILABLE,
            "age_hours": age if age is not None else UNAVAILABLE,
            "sla_hours": sla if sla is not None else UNAVAILABLE,
            "sla_state": sla_state,
            "kb_article_supplied": bool(text(r, "kb_article")),
            "flags": flags, "priority_score": priority})
    resolved_by_cat = counts(i["category"] for i in items
                             if i["status"] == "resolved")
    kb_candidates = sorted(
        cat for cat, n in resolved_by_cat.items() if n >= 3 and not any(
            i["kb_article_supplied"] for i in items if i["category"] == cat))
    open_items = [i for i in items if i["status"] != "resolved"]
    summary = {
        "tickets": len(items), "open_tickets": len(open_items),
        "sla_states": counts(i["sla_state"] for i in items),
        "open_by_priority": counts(i["priority"] for i in open_items),
        "open_by_category": counts(i["category"] for i in open_items),
        "kb_draft_candidates": kb_candidates,
        "account_access_routed": sum(
            1 for i in items if "route_to_identity_process" in i["flags"]),
    }
    return _finish(synthetic, as_of, raw, rows, refused, invalid, dupes,
                   fields, summary, "tickets", items, _queue(items),
                   "supplied ticket metadata only; no credentials "
                   "handled, nothing accessed, no reply sent",
                   ["Triages supplied metadata only; cannot diagnose "
                    "devices or verify resolution quality.",
                    "SLA math uses supplied hours, no business-hour "
                    "calendar."])
