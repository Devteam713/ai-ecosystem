"""Knowledge-base curation over supplied document metadata.

Distinct from research (cited briefs) and project-memory (rules
datapack): taxonomy coverage, ownership, review staleness, duplicate
flags. Edits/publishes/deletes nothing; metadata only."""
from __future__ import annotations
from datetime import date, timedelta
from .common import (UNAVAILABLE, clean_rows, counts, coverage, num,
                     parse_date, rows_from, text)
AGENT = "knowledge-manager-agent"
NEXT_ACTION = ("approval-gated: Erik approves any edit, merge, archive, "
               "or taxonomy change outside this agent")
DEFAULT_INTERVAL = 180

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
    raw = rows_from(data, ("documents", "docs", "records", "data"))
    rows, refused, invalid = clean_rows(raw)
    rows, dupes = _dedupe(rows, "id", "document_id")
    fields = {"id": ("id",), "title": ("title",), "owner": ("owner",),
              "tags": ("tags",), "last_reviewed": ("last_reviewed",)}
    seen_titles, items = {}, []
    for r in rows:
        title = text(r, "title") or ""
        key = title.lower().strip()
        duplicate_of = text(r, "duplicate_of")
        is_dup = bool(duplicate_of) or (key and key in seen_titles)
        if key and key not in seen_titles:
            seen_titles[key] = text(r, "id") or UNAVAILABLE
        tags = ([str(t).strip() for t in r["tags"] if str(t).strip()]
                if isinstance(r.get("tags"), list) else [])
        owner = text(r, "owner")
        reviewed = parse_date(r.get("last_reviewed"))
        interval = num(r.get("review_interval_days"))
        interval_basis = "supplied" if interval else "default_180"
        interval = interval or DEFAULT_INTERVAL
        if reviewed is None:
            state, overdue_days = "no_review_date_supplied", 0
        else:
            due = reviewed + timedelta(days=int(interval))
            overdue_days = max((as_of - due).days, 0)
            state = ("overdue" if due < as_of else
                     "due_soon" if due <= as_of + timedelta(days=30)
                     else "current")
        flags = []
        if not tags:
            flags.append("untagged")
        if not owner:
            flags.append("ownerless")
        if is_dup:
            flags.append("duplicate_candidate")
        if state in ("overdue", "no_review_date_supplied"):
            flags.append(state)
        priority = round(min(overdue_days, 100)
                         + (20 if not tags else 0)
                         + (20 if not owner else 0)
                         + (30 if is_dup else 0)
                         + (25 if state == "no_review_date_supplied" else 0), 2)
        items.append({
            "id": text(r, "id", "document_id") or UNAVAILABLE,
            "title": title or UNAVAILABLE,
            "owner": owner or UNAVAILABLE,
            "tags": tags,
            "status": text(r, "status") or UNAVAILABLE,
            "last_reviewed": reviewed.isoformat() if reviewed else UNAVAILABLE,
            "review_interval_days": int(interval),
            "interval_basis": interval_basis,
            "review_state": state,
            "overdue_days": overdue_days,
            "duplicate_of": duplicate_of or (seen_titles.get(key)
                                             if is_dup else None) or UNAVAILABLE,
            "flags": flags, "priority_score": priority})
    tagged = sum(1 for i in items if i["tags"])
    summary = {
        "documents": len(items),
        "review_states": counts(i["review_state"] for i in items),
        "taxonomy_coverage_pct": (round(100 * tagged / len(items), 2)
                                  if items else UNAVAILABLE),
        "untagged": sum(1 for i in items if "untagged" in i["flags"]),
        "ownerless": sum(1 for i in items if "ownerless" in i["flags"]),
        "duplicate_candidates": sum(
            1 for i in items if "duplicate_candidate" in i["flags"]),
        "all_tags": counts(t for i in items for t in i["tags"]),
    }
    return _finish(synthetic, as_of, raw, rows, refused, invalid, dupes,
                   fields, summary, "documents", items, _queue(items),
                   "supplied document metadata only, local; nothing "
                   "edited, published, moved, or deleted by this agent",
                   ["Metadata curation only; cannot judge accuracy or "
                    "quality of contents.",
                    "Staleness is a review-cadence signal, not proof "
                    "content is wrong."])
