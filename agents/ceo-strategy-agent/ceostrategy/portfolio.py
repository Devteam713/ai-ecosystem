"""Initiative portfolio: cost / impact / effort ranking.

impact_score is the supplied 0-10 rating. priority_score =
impact / sqrt(effort_weeks) - a transparent heuristic that rewards impact
and penalizes effort with diminishing weight; it is NOT an ROI figure.
Cost efficiency is reported separately as impact per $10k. Confidence,
when supplied (0-1), gives an adjusted score shown alongside; ranking
uses the unadjusted score so rated/unrated items stay comparable.
Missing cost/impact/effort => unranked with reason, never zero-filled."""
from __future__ import annotations

import math


def _num(value):
    return float(value) if isinstance(value, (int, float)) \
        and not isinstance(value, bool) else None


def score_initiative(item: dict) -> dict:
    cost, impact = _num(item.get("cost_usd")), _num(item.get("impact_score"))
    effort, conf = _num(item.get("effort_weeks")), _num(item.get("confidence"))
    out = {"id": item.get("id"), "title": item.get("title"),
           "status": item.get("status", "proposed"),
           "owner": item.get("owner"), "linked_okr": item.get("linked_okr"),
           "cost_usd": cost, "impact_score": impact,
           "effort_weeks": effort, "confidence": conf}
    missing = [n for n, v in (("cost_usd", cost), ("impact_score", impact),
                              ("effort_weeks", effort)) if v is None]
    invalid = []
    if impact is not None and not 0 <= impact <= 10:
        invalid.append("impact_score must be 0-10")
    if effort is not None and effort <= 0:
        invalid.append("effort_weeks must be > 0")
    if cost is not None and cost < 0:
        invalid.append("cost_usd must be >= 0")
    if conf is not None and not 0 <= conf <= 1:
        invalid.append("confidence must be 0-1")
    if missing or invalid:
        reasons = ([f"missing {', '.join(missing)}"] if missing else []) \
            + invalid
        return {**out, "available": False, "reason": "; ".join(reasons),
                "priority_score": None}
    priority = impact / math.sqrt(effort)
    return {**out, "available": True,
            "priority_score": round(priority, 4),
            "adjusted_priority_score": round(priority * conf, 4)
            if conf is not None and 0 <= conf <= 1 else None,
            "adjusted_reason": None if conf is not None else
            "confidence not supplied",
            "impact_per_10k_usd": round(impact / (cost / 10000), 4)
            if cost > 0 else None,
            "impact_per_10k_reason": None if cost > 0 else
            "cost is 0; per-dollar ratio undefined",
            "impact_per_effort_week": round(impact / effort, 4)}


def portfolio_report(store: dict, budget_usd: float | None = None) -> dict:
    items = [score_initiative(i) for i in store.get("initiatives") or []]
    if not items:
        return {"available": False, "reason": "no initiatives supplied",
                "initiatives": []}
    ranked = sorted([i for i in items if i["available"]],
                    key=lambda i: (-i["priority_score"],
                                   -(i["impact_per_10k_usd"] or 0)))
    for n, item in enumerate(ranked, 1):
        item["rank"] = n
    by_status: dict[str, dict] = {}
    for i in items:
        bucket = by_status.setdefault(i["status"],
                                      {"count": 0, "cost_usd": 0.0,
                                       "cost_missing": 0})
        bucket["count"] += 1
        if i["cost_usd"] is None:
            bucket["cost_missing"] += 1
        else:
            bucket["cost_usd"] = round(bucket["cost_usd"] + i["cost_usd"], 2)
    report = {
        "available": True, "initiative_count": len(items),
        "ranked_count": len(ranked),
        "unranked": [{"id": i["id"], "reason": i["reason"]}
                     for i in items if not i["available"]],
        "total_cost_usd_known": round(sum(
            i["cost_usd"] for i in items if i["cost_usd"] is not None), 2),
        "cost_missing_count": sum(1 for i in items
                                  if i["cost_usd"] is None),
        "by_status": by_status,
        "ranking": ranked,
        "method": "priority_score = impact_score / sqrt(effort_weeks) "
                  "(heuristic, not ROI); impact_per_10k_usd reported "
                  "separately; confidence-adjusted score shown when "
                  "confidence supplied",
    }
    if budget_usd is not None:
        if budget_usd < 0:
            raise ValueError("budget must be >= 0")
        selected, spent = [], 0.0
        for item in ranked:  # greedy by priority, labeled as such
            if spent + item["cost_usd"] <= budget_usd:
                selected.append(item["id"])
                spent += item["cost_usd"]
        report["budget_fit"] = {
            "budget_usd": budget_usd, "selected_ids": selected,
            "selected_cost_usd": round(spent, 2),
            "remaining_usd": round(budget_usd - spent, 2),
            "selected_impact_total": round(sum(
                i["impact_score"] for i in ranked
                if i["id"] in selected), 2),
            "method": "greedy by priority_score until budget fills; "
                      "not a proven-optimal knapsack selection",
        }
    return report
