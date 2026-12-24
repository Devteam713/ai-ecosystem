"""Fishbone (Ishikawa) categorization of supplied contributing factors.
Categories: people, process, technology, environment, measurement,
materials, other. Unknown categories land in 'other' with a warning.
Factors without supplied evidence are flagged unverified."""
from __future__ import annotations
from .ingest import get, as_list, text

CATEGORIES = ("people", "process", "technology", "environment",
              "measurement", "materials", "other")
ALIASES = {"tech": "technology", "tooling": "technology", "tools": "technology",
           "system": "technology", "systems": "technology",
           "software": "technology", "hardware": "technology",
           "human": "people", "staffing": "people", "training": "people",
           "procedure": "process", "workflow": "process", "policy": "process",
           "external": "environment", "vendor": "environment",
           "monitoring": "measurement", "detection": "measurement",
           "alerting": "measurement", "data": "materials",
           "inputs": "materials", "etc": "other", "misc": "other"}

def _normalize(cat):
    c = str(cat).strip().lower() if cat else ""
    if c in CATEGORIES:
        return c, None
    if c in ALIASES:
        return ALIASES[c], None
    return "other", (f"unknown category {cat!r} bucketed as 'other'"
                     if c else "factor with no category bucketed as 'other'")

def _factors(data):
    raw = get(data, "contributing_factors", "factors", "fishbone")
    items = []
    if isinstance(raw, dict):  # {category: [factor, ...]}
        for cat, vals in raw.items():
            for v in as_list(vals):
                items.append({"category": cat, "factor": v} if not isinstance(v, dict)
                             else {**v, "category": v.get("category", cat)})
    else:
        for v in as_list(raw):
            items.append(v if isinstance(v, dict) else {"factor": v})
    return items

def fishbone(data):
    problem = text(get(data, "problem", "incident", "title", "summary"))
    buckets = {c: [] for c in CATEGORIES}
    warnings = []
    for item in _factors(data):
        factor = text(get(item, "factor", "description", "cause", "name"))
        if not factor:
            warnings.append("factor entry with no description skipped (unavailable)")
            continue
        cat, warn = _normalize(get(item, "category", "type"))
        if warn:
            warnings.append(warn)
        evidence = text(get(item, "evidence", "source"))
        buckets[cat].append({
            "factor": factor,
            "evidence": evidence if evidence else "unavailable",
            "verified": bool(evidence),
        })
    total = sum(len(v) for v in buckets.values())
    unverified = sum(1 for v in buckets.values() for f in v if not f["verified"])
    covered = [c for c in CATEGORIES if buckets[c]]
    empty = [c for c in CATEGORIES if not buckets[c] and c != "other"]
    if total == 0:
        warnings.append("no contributing factors supplied; fishbone unavailable")
    if empty:
        warnings.append(f"categories with no supplied factors (not proof none exist): {empty}")
    return {
        "basis": "supplied factors only; empty category means none supplied, not none exist",
        "problem": problem if problem else "unavailable",
        "categories": buckets,
        "counts": {c: len(buckets[c]) for c in CATEGORIES},
        "total_factors": total,
        "unverified_factors": unverified,
        "categories_covered": covered,
        "categories_empty": empty,
        "warnings": warnings,
    }
