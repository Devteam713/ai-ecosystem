"""SWOT summary + decision log with weighted-criteria option scoring.
Scores are 0-10 per criterion (higher = better on that criterion; define
criteria like 'risk_safety' so higher is better). An option missing a
score is incomplete and unranked - the gap is never filled with 0."""
from __future__ import annotations

from .store import SWOT_KEYS


def _num(value):
    return float(value) if isinstance(value, (int, float)) \
        and not isinstance(value, bool) else None


def swot_report(store: dict) -> dict:
    swot = store.get("swot") or {}
    quadrants, total = {}, 0
    for key in SWOT_KEYS:
        items = []
        for raw in swot.get(key) or []:
            item = {"text": raw.get("text")} if isinstance(raw, dict) \
                else {"text": str(raw)}
            impact = _num(raw.get("impact")) if isinstance(raw, dict) \
                else None
            item["impact"] = impact
            item["evidence"] = raw.get("evidence") \
                if isinstance(raw, dict) else None
            items.append(item)
        total += len(items)
        impacts = [i["impact"] for i in items if i["impact"] is not None]
        quadrants[key] = {
            "count": len(items), "items": items,
            "mean_impact": round(sum(impacts) / len(impacts), 2)
            if impacts else None,
            "mean_impact_reason": None if impacts else
            "no impact scores supplied",
            "top_item": max((i for i in items if i["impact"] is not None),
                            key=lambda i: i["impact"])
            if impacts else (items[0] if items else None),
        }
    if total == 0:
        return {"available": False, "reason": "no SWOT items supplied",
                "quadrants": quadrants}
    return {"available": True, "total_items": total,
            "quadrants": quadrants,
            "method": "impact is the supplied 1-5 rating; means cover "
                      "rated items only"}


def score_decision(decision: dict) -> dict:
    criteria = decision.get("criteria") or []
    weights, problems = {}, []
    for c in criteria:
        name, weight = c.get("name"), _num(c.get("weight"))
        if not name or weight is None or weight <= 0:
            problems.append(f"criterion {name!r} needs a name and a "
                            "positive weight")
        else:
            weights[name] = weight
    total_weight = sum(weights.values())
    options = []
    for opt in decision.get("options") or []:
        scores = opt.get("scores") or {}
        missing = [n for n in weights if _num(scores.get(n)) is None]
        out_of_range = [n for n in weights
                        if _num(scores.get(n)) is not None
                        and not 0 <= _num(scores[n]) <= 10]
        entry = {"name": opt.get("name"), "scores": scores,
                 "notes": opt.get("notes")}
        if problems or not weights:
            entry.update(weighted_score=None, available=False,
                         reason="criteria missing or invalid: "
                                + "; ".join(problems or ["none supplied"]))
        elif missing:
            entry.update(weighted_score=None, available=False,
                         reason=f"missing score for: {', '.join(missing)}")
        elif out_of_range:
            entry.update(weighted_score=None, available=False,
                         reason="scores must be 0-10; out of range: "
                                + ", ".join(out_of_range))
        else:
            entry.update(
                weighted_score=round(sum(
                    weights[n] / total_weight * _num(scores[n])
                    for n in weights), 4),
                available=True)
        options.append(entry)
    ranked = sorted([o for o in options if o["available"]],
                    key=lambda o: -o["weighted_score"])
    for i, o in enumerate(ranked, 1):
        o["rank"] = i
    winner = ranked[0]["name"] if ranked else None
    margin = round(ranked[0]["weighted_score"]
                   - ranked[1]["weighted_score"], 4) \
        if len(ranked) >= 2 else None
    return {"id": decision.get("id"), "title": decision.get("title"),
            "date": decision.get("date"),
            "status": decision.get("status", "open"),
            "context": decision.get("context"),
            "chosen": decision.get("chosen"),
            "criteria": [{"name": n, "weight": w,
                          "normalized_weight": round(w / total_weight, 4)
                          if total_weight else None}
                         for n, w in weights.items()],
            "criteria_problems": problems,
            "options": options, "ranked_options": [o["name"] for o in ranked],
            "scoring_winner": winner, "winner_margin": margin,
            "method": "weighted score = sum(normalized weight x 0-10 "
                      "score); scoring winner is arithmetic, not a "
                      "recommendation to decide without judgement"}


def decision_report(store: dict) -> dict:
    decisions = [score_decision(d) for d in store.get("decisions") or []]
    if not decisions:
        return {"available": False, "reason": "no decisions supplied",
                "decisions": []}
    by_status: dict[str, int] = {}
    for d in decisions:
        by_status[d["status"]] = by_status.get(d["status"], 0) + 1
    return {"available": True, "decision_count": len(decisions),
            "by_status": by_status,
            "open_decisions": [d["id"] for d in decisions
                               if d["status"] == "open"],
            "decisions": decisions}
