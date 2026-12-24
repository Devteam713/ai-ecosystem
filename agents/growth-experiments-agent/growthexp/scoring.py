
"""ICE scoring + backlog over supplied experiment rows."""
from __future__ import annotations
from .ingest import get, parse_number, coverage

FIELDS = {"id": ("id", "experiment_id"), "name": ("name", "experiment", "title"),
          "hypothesis": ("hypothesis",), "impact": ("impact",),
          "confidence": ("confidence",), "ease": ("ease",),
          "status": ("status",), "owner": ("owner",), "metric": ("metric",)}

def ice_score(impact, confidence, ease):
    """ICE = mean of Impact, Confidence, Ease, each 1-10 (heuristic)."""
    for label, v in (("impact", impact), ("confidence", confidence), ("ease", ease)):
        if v is None:
            return {"value": None, "available": False,
                    "reason": f"{label} missing; ICE not guessed"}
        if not 1 <= v <= 10:
            return {"value": None, "available": False,
                    "reason": f"{label}={v} outside 1-10 scale"}
    return {"value": round((impact + confidence + ease) / 3, 2),
            "available": True, "method": "mean(impact, confidence, ease), each 1-10"}

def backlog(ds, status=None):
    items, unscored = [], []
    for r in ds["rows"]:
        st = (str(get(r, *FIELDS["status"]) or "idea")).strip().lower()
        if status and st != status.lower():
            continue
        entry = {"id": get(r, *FIELDS["id"]), "name": get(r, *FIELDS["name"]),
                 "hypothesis": get(r, *FIELDS["hypothesis"]), "status": st,
                 "owner": get(r, *FIELDS["owner"]), "metric": get(r, *FIELDS["metric"]),
                 "impact": parse_number(get(r, "impact")),
                 "confidence": parse_number(get(r, "confidence")),
                 "ease": parse_number(get(r, "ease"))}
        entry["ice"] = ice_score(entry["impact"], entry["confidence"], entry["ease"])
        (items if entry["ice"]["available"] else unscored).append(entry)
    items.sort(key=lambda e: e["ice"]["value"], reverse=True)
    for i, e in enumerate(items, 1):
        e["rank"] = i
    by_status = {}
    for r in ds["rows"]:
        st = (str(get(r, *FIELDS["status"]) or "idea")).strip().lower()
        by_status[st] = by_status.get(st, 0) + 1
    return {"coverage": coverage(ds, FIELDS), "ranked": items,
            "unscored": unscored, "by_status": by_status,
            "note": "ICE is a prioritization heuristic from supplied inputs, "
                    "not a forecast of results."}
