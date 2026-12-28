"""Security architecture design review over supplied records.

Distinct from security-engineer (control register lifecycle): STRIDE
threat-model completeness, residual threats, review currency per
component. Approves no architecture. Defensive, authorized only."""
from __future__ import annotations
from datetime import date, timedelta
from .common import (UNAVAILABLE, clean_rows, counts, coverage, num,
                     parse_date, rows_from, text)
AGENT = "security-architect-agent"
NEXT_ACTION = ("approval-gated: Erik reviews the design gaps and approves "
               "any architecture change outside this agent")
STRIDE = {"spoofing", "tampering", "repudiation", "information_disclosure",
          "denial_of_service", "elevation_of_privilege"}
CRITICALITY = {"critical": 4, "high": 3, "medium": 2, "low": 1}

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
    raw = rows_from(data, ("components", "designs", "records", "data"))
    rows, refused, invalid = clean_rows(raw)
    rows, dupes = _dedupe(rows, "id", "component_id")
    fields = {"id": ("id",), "data_classification": ("data_classification",),
              "trust_boundaries": ("trust_boundaries",),
              "stride_covered": ("stride_covered",),
              "threats_identified": ("threats_identified",),
              "threats_mitigated": ("threats_mitigated",),
              "review_due": ("review_due",)}
    items = []
    for r in rows:
        covered_raw = r.get("stride_covered")
        covered = ({str(c).strip().lower().replace(" ", "_")
                    for c in covered_raw} if isinstance(covered_raw, list)
                   else set())
        recognized = covered & STRIDE
        crit = (text(r, "asset_criticality", "criticality") or "").lower()
        status = (text(r, "status") or "").lower() or None
        ti, tm = num(r.get("threats_identified")), num(r.get("threats_mitigated"))
        residual = (int(ti - tm) if ti is not None and tm is not None
                    and ti >= tm else None)
        due = parse_date(r.get("review_due"))
        if status == "retired":
            state = "retired"
        elif due is None:
            state = "no_review_date_supplied"
        elif due < as_of:
            state = "overdue"
        elif due <= as_of + timedelta(days=30):
            state = "due_soon"
        else:
            state = "current"
        flags = []
        gaps = sorted(STRIDE - recognized)
        if gaps and status != "retired":
            flags.append("stride_categories_uncovered")
        if covered - STRIDE:
            flags.append("stride_category_unrecognized")
        if residual:
            flags.append("residual_threats_open")
        if ti is not None and tm is not None and tm > ti:
            flags.append("mitigated_exceeds_identified")
        if crit in ("critical", "high") and not text(r, "data_classification"):
            flags.append("data_classification_missing")
        if crit in ("critical", "high") and not r.get("trust_boundaries"):
            flags.append("trust_boundaries_missing")
        if state in ("overdue", "no_review_date_supplied"):
            flags.append(state)
        priority = 0 if state == "retired" else round(
            CRITICALITY.get(crit, 2) * (len(gaps) * 10 + (residual or 0) * 5)
            + (100 if state == "overdue" else 0)
            + (40 if state == "no_review_date_supplied" else 0), 2)
        items.append({
            "id": text(r, "id", "component_id") or UNAVAILABLE,
            "name": text(r, "name", "title") or UNAVAILABLE,
            "asset_criticality": crit if crit in CRITICALITY else UNAVAILABLE,
            "data_classification": text(r, "data_classification") or UNAVAILABLE,
            "stride_covered": sorted(recognized),
            "stride_gaps": gaps,
            "stride_completeness_pct": round(100 * len(recognized) / 6, 2),
            "threats_identified": ti if ti is not None else UNAVAILABLE,
            "threats_mitigated": tm if tm is not None else UNAVAILABLE,
            "residual_threats": residual if residual is not None else UNAVAILABLE,
            "review_state": state,
            "review_due": due.isoformat() if due else UNAVAILABLE,
            "flags": flags, "priority_score": priority})
    active = [i for i in items if i["review_state"] != "retired"]
    summary = {
        "components": len(items), "active_components": len(active),
        "review_states": counts(i["review_state"] for i in items),
        "mean_stride_completeness_pct": (
            round(sum(i["stride_completeness_pct"] for i in active)
                  / len(active), 2) if active else UNAVAILABLE),
        "residual_threats_total": sum(
            i["residual_threats"] for i in active
            if isinstance(i["residual_threats"], int)),
        "components_with_stride_gaps": sum(1 for i in active if i["stride_gaps"]),
    }
    return _finish(synthetic, as_of, raw, rows, refused, invalid, dupes,
                   fields, summary, "components", items, _queue(items),
                   "defensive, authorized-target only; supplied design "
                   "records only; no architecture approved by this agent",
                   ["Reviews supplied records only; cannot confirm the "
                    "design matches the built system.",
                    "STRIDE coverage is a completeness checklist, not "
                    "proof threats were found or mitigations work."])
