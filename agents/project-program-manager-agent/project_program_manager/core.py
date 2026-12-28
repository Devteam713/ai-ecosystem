"""Project/program status pack over supplied records.

Distinct from product-manager (roadmap) and launch-manager (launch
checklist): portfolio milestone/RAID health with computed RAG rules.
Assigns nothing, changes no plan."""
from __future__ import annotations
from datetime import date, timedelta
from .common import (UNAVAILABLE, clean_rows, counts, coverage, num,
                     parse_date, rows_from, text)
AGENT = "project-program-manager-agent"
NEXT_ACTION = ("approval-gated: Erik decides escalation, resourcing, or "
               "date changes outside this agent")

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
    raw = rows_from(data, ("projects", "programs", "records", "data"))
    rows, refused, invalid = clean_rows(raw)
    rows, dupes = _dedupe(rows, "id", "project_id")
    fields = {"id": ("id",), "status": ("status",), "owner": ("owner",),
              "milestones_total": ("milestones_total",),
              "next_milestone_due": ("next_milestone_due",),
              "issues_open": ("issues_open",),
              "dependencies_blocked": ("dependencies_blocked",)}
    items = []
    for r in rows:
        status = (text(r, "status") or "").lower() or None
        mt, mc = num(r.get("milestones_total")), num(r.get("milestones_completed"))
        completion = (round(100 * mc / mt, 2)
                      if mt and mc is not None else None)
        due = parse_date(r.get("next_milestone_due"))
        overdue_days = (as_of - due).days if due and due < as_of else 0
        risks, issues = num(r.get("risks_open")), num(r.get("issues_open"))
        blocked = num(r.get("dependencies_blocked"))
        assumptions = num(r.get("assumptions_open"))
        missing_key = mt is None or due is None or issues is None \
            or blocked is None
        flags, reasons = [], []
        if status == "completed":
            rag = "complete"
        elif overdue_days > 0 or (blocked or 0) > 0 or (issues or 0) >= 3:
            rag = "red"
            if overdue_days > 0:
                reasons.append("next milestone overdue")
            if (blocked or 0) > 0:
                reasons.append("blocked dependencies")
            if (issues or 0) >= 3:
                reasons.append("open issues >= 3")
        elif (due and due <= as_of + timedelta(days=14)) \
                or (risks or 0) >= 3 or missing_key:
            rag = "amber"
            if due and due <= as_of + timedelta(days=14):
                reasons.append("milestone due within 14d")
            if (risks or 0) >= 3:
                reasons.append("open risks >= 3")
            if missing_key:
                reasons.append("key fields missing")
        else:
            rag = "green"
        if missing_key and status != "completed":
            flags.append("key_fields_missing")
        if overdue_days:
            flags.append("milestone_overdue")
        priority = 0 if rag in ("green", "complete") else round(
            (100 if rag == "red" else 40) + overdue_days
            + (issues or 0) * 10 + (blocked or 0) * 15, 2)
        items.append({
            "id": text(r, "id", "project_id") or UNAVAILABLE,
            "name": text(r, "name", "title") or UNAVAILABLE,
            "status": status or UNAVAILABLE,
            "owner": text(r, "owner") or UNAVAILABLE,
            "milestone_completion_pct": completion if completion is not None
                else UNAVAILABLE,
            "next_milestone_due": due.isoformat() if due else UNAVAILABLE,
            "milestone_overdue_days": overdue_days,
            "raid": {"risks_open": risks if risks is not None else UNAVAILABLE,
                     "assumptions_open": assumptions
                         if assumptions is not None else UNAVAILABLE,
                     "issues_open": issues if issues is not None else UNAVAILABLE,
                     "dependencies_blocked": blocked
                         if blocked is not None else UNAVAILABLE},
            "rag_computed": rag, "rag_reasons": reasons,
            "rag_supplied": text(r, "rag") or UNAVAILABLE,
            "flags": flags, "priority_score": priority})
    summary = {
        "projects": len(items),
        "rag_computed": counts(i["rag_computed"] for i in items),
        "statuses": counts(i["status"] for i in items),
        "projects_milestone_overdue": sum(
            1 for i in items if i["milestone_overdue_days"] > 0),
    }
    return _finish(synthetic, as_of, raw, rows, refused, invalid, dupes,
                   fields, summary, "projects", items, _queue(items),
                   "supplied project records only; nothing assigned, "
                   "messaged, or changed by this agent",
                   ["Status arithmetic on supplied records only; cannot "
                    "verify progress or RAID completeness.",
                    "Computed RAG is a stated rule pack for triage, not "
                    "a delivery guarantee."])
