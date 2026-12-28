"""UX research synthesis over supplied aggregate findings.

Distinct from designer-brand (brand) and product-manager (roadmap):
theme rollups, affected rates with sample-size confidence labels,
severity queue. Recruits/contacts nobody; counts only."""
from __future__ import annotations
from datetime import date
from .common import (UNAVAILABLE, clean_rows, counts, coverage, num,
                     rows_from, severity, text)
AGENT = "ux-researcher-agent"
NEXT_ACTION = ("approval-gated: Erik decides design/product response "
               "and any follow-up study outside this agent")
SEV_WEIGHT = {"critical": 40, "high": 25, "medium": 12, "low": 5, "info": 1}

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

def _confidence(total):
    if total is None:
        return "unavailable"
    if total >= 30:
        return "larger_sample"
    if total >= 8:
        return "small_sample"
    return "very_small_sample"

def analyze(data, as_of=None, synthetic=False):
    as_of = as_of or date.today()
    raw = rows_from(data, ("findings", "records", "data"))
    rows, refused, invalid = clean_rows(raw)
    rows, dupes = _dedupe(rows, "id", "finding_id")
    fields = {"id": ("id",), "theme": ("theme",), "severity": ("severity",),
              "participants_affected": ("participants_affected",),
              "participants_total": ("participants_total",),
              "method": ("method",)}
    items = []
    for r in rows:
        affected = num(r.get("participants_affected"))
        total = num(r.get("participants_total"))
        rate = (round(100 * affected / total, 2)
                if affected is not None and total else None)
        sev = severity(r.get("severity"))
        status = (text(r, "status") or "").lower() or None
        confidence = _confidence(total)
        flags = []
        if rate is None:
            flags.append("affected_rate_unavailable")
        if confidence == "very_small_sample":
            flags.append("very_small_sample")
        plan_gaps = [k for k in ("objective", "success_metric")
                     if k in r and not text(r, k)]
        if plan_gaps:
            flags.append("research_plan_incomplete")
        priority = 0 if status in ("addressed", "closed") else round(
            SEV_WEIGHT.get(sev, 8) * (rate if rate is not None else 25) / 25, 2)
        items.append({
            "id": text(r, "id", "finding_id") or UNAVAILABLE,
            "theme": text(r, "theme") or UNAVAILABLE,
            "severity": sev or UNAVAILABLE,
            "method": text(r, "method") or UNAVAILABLE,
            "status": status or UNAVAILABLE,
            "participants_affected": affected if affected is not None
                else UNAVAILABLE,
            "participants_total": total if total is not None else UNAVAILABLE,
            "affected_rate_pct": rate if rate is not None else UNAVAILABLE,
            "confidence_label": confidence,
            "plan_gaps": plan_gaps,
            "flags": flags, "priority_score": priority})
    themes = {}
    for i in items:
        t = themes.setdefault(i["theme"], {"findings": 0, "rates": []})
        t["findings"] += 1
        if isinstance(i["affected_rate_pct"], (int, float)):
            t["rates"].append(i["affected_rate_pct"])
    for t in themes.values():
        t["mean_affected_rate_pct"] = (round(sum(t["rates"]) / len(t["rates"]), 2)
                                       if t["rates"] else UNAVAILABLE)
        del t["rates"]
    summary = {
        "findings": len(items),
        "severities": counts(i["severity"] for i in items),
        "confidence_labels": counts(i["confidence_label"] for i in items),
        "by_theme": themes,
    }
    return _finish(synthetic, as_of, raw, rows, refused, invalid, dupes,
                   fields, summary, "findings", items, _queue(items),
                   "supplied aggregate findings only; nobody recruited, "
                   "contacted, or identified by this agent",
                   ["Synthesizes supplied findings only; cannot verify "
                    "study quality or representativeness.",
                    "Rates describe the supplied sample, not the user "
                    "population; no inference claimed."])
