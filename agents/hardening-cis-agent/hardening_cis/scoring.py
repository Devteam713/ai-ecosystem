"""Hardening scores from supplied results only.

Score = pass / (pass + fail) * 100. `na` and unavailable results are
excluded from the denominator and counted separately; a denominator
of zero makes the score unavailable, never 0 or 100. A severity-
weighted score (critical 4, high 3, medium 2, low 1) is reported
alongside. Catalog controls with no supplied result for a host are
not_assessed (unavailable), not failures. Duplicate host+control
rows: latest checked_at wins (undated rows keep file order), and the
merge is flagged.
"""
from __future__ import annotations

from .catalog import BY_ID, CATALOG, SEVERITY_WEIGHT


def dedupe(rows: list[dict]) -> dict:
    """Collapse to one row per (host, control_id). Unkeyable rows
    (no host or no control_id) are counted and excluded, never merged."""
    best, unkeyable = {}, 0
    for r in rows:
        if not r["host"] or not r["control_id"]:
            unkeyable += 1
            continue
        key = (r["host"], r["control_id"])
        cur = best.get(key)
        if cur is None:
            best[key] = {**r, "duplicate_count": 0, "result_conflict": False}
            continue
        cur["duplicate_count"] += 1
        if r["result"] != cur["result"]:
            cur["result_conflict"] = True
        # Latest checked_at wins; undated never beats dated; ties keep
        # the later file row.
        new_date, cur_date = r["checked_at"], cur["checked_at"]
        if (new_date and not cur_date) or (
                new_date and cur_date and new_date >= cur_date) or (
                not new_date and not cur_date):
            keep = {k: cur[k] for k in ("duplicate_count", "result_conflict")}
            best[key] = {**r, **keep}
    register = sorted(best.values(),
                      key=lambda r: (r["host"], r["control_id"]))
    return {
        "register": register,
        "unique_host_controls": len(register),
        "duplicates_merged": sum(r["duplicate_count"] for r in register),
        "unkeyable_rows": unkeyable,
        "result_conflicts": sum(1 for r in register if r["result_conflict"]),
    }


def _score(rows: list[dict]) -> dict:
    counts = {"pass": 0, "fail": 0, "na": 0, "unavailable": 0}
    w_pass = w_total = 0
    for r in rows:
        counts[r["result"] or "unavailable"] += 1
        if r["result"] in ("pass", "fail") and r["severity"]:
            w = SEVERITY_WEIGHT[r["severity"]]
            w_total += w
            if r["result"] == "pass":
                w_pass += w
    denom = counts["pass"] + counts["fail"]
    return {
        "counts": counts,
        "score_percent": (round(100 * counts["pass"] / denom, 1)
                          if denom else None),
        "score_note": (None if denom else
                       "unavailable: no pass/fail results supplied"),
        "severity_weighted_score_percent": (
            round(100 * w_pass / w_total, 1) if w_total else None),
        "method": "pass/(pass+fail)*100; na and unavailable excluded "
                  "from denominator and counted separately; weighted "
                  "uses critical=4 high=3 medium=2 low=1",
    }


def score_report(register: list[dict]) -> dict:
    hosts = sorted({r["host"] for r in register})
    per_host = {}
    for host in hosts:
        rows = [r for r in register if r["host"] == host]
        assessed = {r["control_id"] for r in rows if r["control_known"]}
        per_host[host] = {
            **_score(rows),
            "catalog_controls_assessed": len(assessed),
            "catalog_controls_total": len(CATALOG),
            "not_assessed_control_ids": sorted(
                set(BY_ID) - assessed),
            "not_assessed_note": "no supplied result = unavailable, "
                                 "not a failure",
            "unknown_control_ids": sorted(
                {r["control_id"] for r in rows if not r["control_known"]}),
        }
    categories = sorted({r["category"] for r in register if r["category"]})
    per_category = {
        cat: _score([r for r in register if r["category"] == cat])
        for cat in categories
    }
    return {
        "overall": _score(register),
        "per_host": per_host,
        "per_category": per_category,
        "hosts": hosts,
    }
