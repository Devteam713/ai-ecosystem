"""Privacy engineering register over supplied inventory metadata.

Distinct from legal-compliance (contracts) and grc-compliance
(control mapping): personal-data inventory completeness, minimization
gaps, retention currency, DSAR age tracking. Metadata only, never
personal data; no legal conclusions. Defensive, authorized only."""
from __future__ import annotations
from datetime import date, timedelta
from .common import (UNAVAILABLE, boolean, clean_rows, counts, coverage,
                     num, parse_date, rows_from, text)
AGENT = "privacy-engineer-agent"
NEXT_ACTION = ("approval-gated: Erik/counsel decide purpose, basis, "
               "retention, and DSAR outcomes outside this agent")
SENSITIVE = {"health", "biometric", "precise_location",
             "financial_account", "government_id", "minors"}
POINTS = {"purpose": 25, "lawful_basis": 25, "categories": 20,
          "owner": 15, "retention_review_due": 15}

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
    raw = rows_from(data, ("data_assets", "assets", "records", "data"))
    rows, refused, invalid = clean_rows(raw)
    rows, dupes = _dedupe(rows, "id", "asset_id")
    fields = {"id": ("id",), "purpose": ("purpose",),
              "lawful_basis": ("lawful_basis",),
              "categories": ("categories",), "owner": ("owner",),
              "retention_review_due": ("retention_review_due",),
              "dsar_oldest_days": ("dsar_oldest_days",)}
    items = []
    for r in rows:
        cats = ([str(c).strip().lower() for c in r["categories"]]
                if isinstance(r.get("categories"), list) else [])
        sensitive = sorted(set(cats) & SENSITIVE)
        due = parse_date(r.get("retention_review_due"))
        if due is None:
            state = "no_retention_date_supplied"
        elif due < as_of:
            state = "overdue"
        elif due <= as_of + timedelta(days=30):
            state = "due_soon"
        else:
            state = "current"
        present = {"purpose": bool(text(r, "purpose")),
                   "lawful_basis": bool(text(r, "lawful_basis")),
                   "categories": bool(cats),
                   "owner": bool(text(r, "owner")),
                   "retention_review_due": due is not None}
        gaps = [k for k, ok in present.items() if not ok]
        minimized = boolean(r.get("minimization_reviewed"))
        dsar_age = num(r.get("dsar_oldest_days"))
        dsar_open = num(r.get("dsar_open_count"))
        flags = []
        if sensitive:
            flags.append("sensitive_categories_present")
        if minimized is not True:
            flags.append("minimization_not_reviewed")
        if dsar_age is not None and dsar_age > 30:
            flags.append("dsar_over_30d")
        if state in ("overdue", "no_retention_date_supplied"):
            flags.append("retention_review_" + state)
        if gaps:
            flags.append("inventory_incomplete")
        priority = round((50 if sensitive else 0) + len(gaps) * 10
                         + (60 if "dsar_over_30d" in flags else 0)
                         + (40 if state == "overdue" else 0), 2)
        items.append({
            "id": text(r, "id", "asset_id") or UNAVAILABLE,
            "name": text(r, "name") or UNAVAILABLE,
            "owner": text(r, "owner") or UNAVAILABLE,
            "purpose": text(r, "purpose") or UNAVAILABLE,
            "lawful_basis_supplied_label": text(r, "lawful_basis") or UNAVAILABLE,
            "categories": cats,
            "sensitive_categories": sensitive,
            "minimization_reviewed": minimized if minimized is not None
                else UNAVAILABLE,
            "inventory_completeness_score": sum(
                POINTS[k] for k, ok in present.items() if ok),
            "inventory_gaps": gaps,
            "retention_review_state": state,
            "dsar_open_count": dsar_open if dsar_open is not None else UNAVAILABLE,
            "dsar_oldest_days": dsar_age if dsar_age is not None else UNAVAILABLE,
            "flags": flags, "priority_score": priority})
    summary = {
        "data_assets": len(items),
        "retention_review_states": counts(
            i["retention_review_state"] for i in items),
        "assets_with_sensitive_categories": sum(
            1 for i in items if i["sensitive_categories"]),
        "assets_dsar_over_30d": sum(1 for i in items
                                    if "dsar_over_30d" in i["flags"]),
        "mean_inventory_completeness": (
            round(sum(i["inventory_completeness_score"] for i in items)
                  / len(items), 2) if items else UNAVAILABLE),
    }
    return _finish(synthetic, as_of, raw, rows, refused, invalid, dupes,
                   fields, summary, "data_assets", items, _queue(items),
                   "defensive, metadata only; no personal data ingested "
                   "and no legal conclusion by this agent",
                   ["Tracks supplied metadata only; cannot discover "
                    "stores or verify retention/deletion happened.",
                    "Not legal advice; basis labels and DSAR ages are "
                    "supplied workflow data."])
