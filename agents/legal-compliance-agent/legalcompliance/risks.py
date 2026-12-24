"""Risk register scoring: score = likelihood x impact, each an integer
1-5 as supplied. Bands: 1-4 low, 5-9 medium, 10-16 high, 17-25
critical. Missing/out-of-range inputs make that risk's score
unavailable; it is excluded from averages with the count stated. The
score ranks the register as recorded -- it is not a legal risk opinion."""
from __future__ import annotations

from .ingest import Register, rows, unavailable


def band(score: int) -> str:
    return ("low" if score <= 4 else "medium" if score <= 9
            else "high" if score <= 16 else "critical")


def _score_input(value) -> int | None:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    return int(value) if float(value).is_integer() and 1 <= value <= 5 else None


def risk_register(reg: Register) -> dict:
    if reg.section("risks") is None:
        return {"available": False, **unavailable(
            "no 'risks' section in register")}
    views = []
    for r in rows(reg, "risks"):
        likelihood, impact = _score_input(r.get("likelihood")), \
            _score_input(r.get("impact"))
        scored = likelihood is not None and impact is not None
        score = likelihood * impact if scored else None
        views.append({
            "id": r.get("id"), "title": r.get("title"),
            "category": r.get("category"), "owner": r.get("owner"),
            "status": r.get("status"), "mitigation": r.get("mitigation"),
            "likelihood": likelihood, "impact": impact,
            "score": ({"value": score, "available": True, "band": band(score)}
                      if scored else unavailable(
                          "likelihood and impact must both be integers 1-5; "
                          f"got likelihood={r.get('likelihood')!r}, "
                          f"impact={r.get('impact')!r}")),
            "missing_fields": [f for f, v in
                               (("title", r.get("title")),
                                ("owner", r.get("owner")),
                                ("mitigation", r.get("mitigation"))) if not v],
        })
    scored_views = [v for v in views if v["score"]["available"]]
    by_band: dict[str, int] = {}
    for v in scored_views:
        by_band[v["score"]["band"]] = by_band.get(v["score"]["band"], 0) + 1
    ranked = sorted(scored_views, key=lambda v: -v["score"]["value"])
    return {
        "available": True, "total": len(views),
        "scored": len(scored_views),
        "unscored": len(views) - len(scored_views),
        "by_band": by_band,
        "average_score": ({"value": round(
            sum(v["score"]["value"] for v in scored_views) / len(scored_views), 2),
            "available": True,
            "basis": f"{len(scored_views)} scored risks; unscored excluded"}
            if scored_views else unavailable("no risk has valid 1-5 inputs")),
        "top_risks": ranked[:5],
        "without_mitigation": [v["id"] for v in views if not v["mitigation"]],
        "risks": views,
    }
