"""Intel register: dedupe supplied indicators.

Key = (indicator_type, refanged value). The refanged value is an
internal key only; public views carry the defanged form. Merging
keeps all sources, earliest first_seen, latest last_seen, latest
expiry, highest confidence, union of tags/stack, and revoked-wins
(fail-closed: if any supplied row says revoked, the merged indicator
is revoked and the conflict is flagged). Rows with no indicator
value are unkeyable: counted and excluded, never merged.
"""
from __future__ import annotations


def dedupe(rows: list[dict]) -> dict:
    best, unkeyable = {}, 0
    for r in rows:
        if not r["_key_value"]:
            unkeyable += 1
            continue
        key = (r["indicator_type"] or "type_unavailable", r["_key_value"])
        cur = best.get(key)
        if cur is None:
            best[key] = {
                **r,
                "sources": [r["source"]] if r["source"] else [],
                "duplicate_count": 0,
                "status_conflict": False,
            }
            continue
        cur["duplicate_count"] += 1
        if r["source"] and r["source"] not in cur["sources"]:
            cur["sources"].append(r["source"])
        for field, pick in (("first_seen", min), ("last_seen", max),
                            ("expiry", max)):
            vals = [v for v in (cur[field], r[field]) if v]
            cur[field] = pick(vals) if vals else None
        confs = [c for c in (cur["confidence"], r["confidence"])
                 if c is not None]
        if confs and max(confs) != cur["confidence"]:
            cur["confidence"] = max(confs)
            cur["confidence_source"] = "highest_of_merged_rows"
        cur["tags"] = sorted(set(cur["tags"]) | set(r["tags"]))
        cur["stack"] = sorted(set(cur["stack"]) | set(r["stack"]))
        for field in ("title", "description", "sector"):
            if not cur[field] and r[field]:
                cur[field] = r[field]
        statuses = {cur["status_supplied"], r["status_supplied"]} - {None}
        if len(statuses) > 1:
            cur["status_conflict"] = True
        if "revoked" in statuses:
            cur["status_supplied"] = "revoked"  # fail-closed
        elif r["status_supplied"] and not cur["status_supplied"]:
            cur["status_supplied"] = r["status_supplied"]
    register = sorted(best.values(),
                      key=lambda r: (r["indicator_type"] or "",
                                     r["indicator_defanged"] or ""))
    return {
        "register": register,
        "unique_indicators": len(register),
        "duplicates_merged": sum(r["duplicate_count"] for r in register),
        "unkeyable_rows": unkeyable,
        "status_conflicts": sum(1 for r in register if r["status_conflict"]),
    }


def public_row(r: dict) -> dict:
    """Output view: defanged indicator only, no internal key value."""
    def d(v):
        return v.isoformat() if v else None
    return {
        "indicator_type": r["indicator_type"],
        "indicator_type_source": r["indicator_type_source"],
        "indicator_defanged": r["indicator_defanged"],
        "sources": r.get("sources") or ([r["source"]] if r["source"] else []),
        "confidence": r["confidence"],
        "confidence_source": r["confidence_source"],
        "first_seen": d(r["first_seen"]),
        "last_seen": d(r["last_seen"]),
        "expiry": d(r["expiry"]),
        "status_supplied": r["status_supplied"],
        "tags": r["tags"],
        "stack": r["stack"],
        "sector": r["sector"],
        "title": r["title"],
        "description": r["description"],
        "duplicate_count": r.get("duplicate_count", 0),
        "status_conflict": r.get("status_conflict", False),
    }
