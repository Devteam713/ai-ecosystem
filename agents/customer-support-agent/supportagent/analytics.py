"""CSAT tracking + resolution / first-response time analytics.

Missing inputs -> {"available": false, "reason": ...}, never invented.
Negative durations (resolved before created) are excluded and counted
as data errors, not silently averaged in.
"""
from __future__ import annotations

import math
import statistics

from .ingest import CLOSED_STATUSES
from .queue import DEFAULT_SLA


def _unavailable(reason):
    return {"available": False, "value": None, "reason": reason}


def _stats(values):
    ordered = sorted(values)
    p90_idx = max(0, math.ceil(0.90 * len(ordered)) - 1)
    return {
        "count": len(values),
        "mean_hours": round(statistics.fmean(values), 2),
        "median_hours": round(statistics.median(values), 2),
        "p90_hours": round(ordered[p90_idx], 2),
        "min_hours": round(ordered[0], 2),
        "max_hours": round(ordered[-1], 2),
    }


def _durations(ds, end_field):
    values, negative, missing = [], 0, 0
    per_ticket = []
    for row in ds.rows:
        if not row.get("created_at") or not row.get(end_field):
            missing += 1
            continue
        hours = (row[end_field] - row["created_at"]).total_seconds() / 3600
        if hours < 0:
            negative += 1
            continue
        values.append(hours)
        per_ticket.append((row, hours))
    return values, per_ticket, negative, missing


def _group_stats(per_ticket, key):
    groups = {}
    for row, hours in per_ticket:
        label = row.get(key) or "unknown"
        groups.setdefault(label, []).append(hours)
    return {label: _stats(vals) for label, vals in sorted(groups.items())}


def resolution_analytics(ds, policy=None):
    policy = policy or DEFAULT_SLA
    out = {}
    for name, end_field, sla_idx in (
            ("resolution_time", "resolved_at", 1),
            ("first_response_time", "first_response_at", 0)):
        values, per_ticket, negative, missing = _durations(ds, end_field)
        if not values:
            out[name] = _unavailable(
                f"no tickets with both created_at and {end_field} "
                f"(missing on {missing} rows) - unavailable")
            out[name].update({"excluded_missing": missing,
                              "excluded_negative_duration": negative})
            continue
        within = [(row, h) for row, h in per_ticket
                  if row.get("priority") in policy]
        attainment = None
        if within:
            met = sum(1 for row, h in within if h <= policy[row["priority"]][sla_idx])
            attainment = {
                "tickets_with_known_priority": len(within),
                "within_sla": met,
                "attainment_pct": round(100.0 * met / len(within), 2),
            }
        out[name] = {
            "available": True,
            **_stats(values),
            "excluded_missing": missing,
            "excluded_negative_duration": negative,
            "by_priority": _group_stats(per_ticket, "priority"),
            "by_category": _group_stats(per_ticket, "category"),
            "sla_attainment": attainment or _unavailable(
                "priority missing on timed tickets - SLA attainment unavailable"),
        }
    return out


def csat_analytics(ds):
    scored = [r for r in ds.rows if r.get("csat") is not None]
    if not scored:
        return {"available": False, "value": None,
                "reason": "no csat scores in export - CSAT unavailable, "
                          "never estimated",
                "responses": 0, "tickets_total": ds.row_count}
    scores = [r["csat"] for r in scored]
    resolved = sum(1 for r in ds.rows if r.get("status") in CLOSED_STATUSES)
    distribution = {str(i): sum(1 for s in scores if round(s) == i)
                    for i in range(1, 6)}

    def group(key):
        groups = {}
        for r in scored:
            groups.setdefault(r.get(key) or "unknown", []).append(r["csat"])
        return {label: {"responses": len(v),
                        "mean_csat": round(statistics.fmean(v), 2)}
                for label, v in sorted(groups.items())}

    return {
        "available": True,
        "responses": len(scores),
        "tickets_total": ds.row_count,
        "response_rate_pct_of_all_tickets":
            round(100.0 * len(scores) / ds.row_count, 2) if ds.row_count else None,
        "resolved_or_closed_tickets": resolved,
        "response_rate_pct_of_resolved":
            round(100.0 * len(scores) / resolved, 2) if resolved else None,
        "mean_csat": round(statistics.fmean(scores), 2),
        "median_csat": statistics.median(scores),
        "satisfied_pct_4_or_5":
            round(100.0 * sum(1 for s in scores if s >= 4) / len(scores), 2),
        "dissatisfied_pct_1_or_2":
            round(100.0 * sum(1 for s in scores if s <= 2) / len(scores), 2),
        "distribution_1_to_5": distribution,
        "by_category": group("category"),
        "by_priority": group("priority"),
        "note": "CSAT describes only customers who responded; non-respondents "
                "are unknown, not satisfied or dissatisfied.",
    }
