
"""Keyword register over supplied rows. No live SERP/volume data."""
from __future__ import annotations
from .ingest import get, parse_number, coverage

FIELDS = {"keyword": ("keyword", "query", "term"),
          "volume": ("volume", "search_volume", "monthly_volume"),
          "difficulty": ("difficulty", "keyword_difficulty", "kd"),
          "intent": ("intent",), "target_url": ("target_url", "url", "page"),
          "current_rank": ("current_rank", "rank", "position")}

def keyword_register(ds):
    items, incomplete = [], []
    for r in ds["rows"]:
        kw = get(r, *FIELDS["keyword"])
        vol = parse_number(get(r, *FIELDS["volume"]))
        diff = parse_number(get(r, *FIELDS["difficulty"]))
        entry = {"keyword": kw, "volume": vol, "difficulty": diff,
                 "intent": get(r, "intent"), "target_url": get(r, *FIELDS["target_url"]),
                 "current_rank": parse_number(get(r, *FIELDS["current_rank"]))}
        if vol is None or diff is None or not 0 <= diff <= 100:
            entry["opportunity"] = {"value": None, "available": False,
                "reason": "volume and/or difficulty (0-100) missing or invalid; "
                          "opportunity not estimated"}
            incomplete.append(entry)
        else:
            # Heuristic only: rewards volume, penalizes difficulty.
            entry["opportunity"] = {"value": round(vol * (100 - diff) / 100, 1),
                "available": True,
                "method": "heuristic: volume*(100-difficulty)/100, supplied inputs only"}
            items.append(entry)
    items.sort(key=lambda e: e["opportunity"]["value"], reverse=True)
    by_intent = {}
    for r in ds["rows"]:
        intent = str(get(r, "intent") or "unspecified").strip().lower()
        by_intent[intent] = by_intent.get(intent, 0) + 1
    return {"coverage": coverage(ds, FIELDS), "ranked_by_opportunity": items,
            "incomplete": incomplete, "by_intent": by_intent,
            "note": "Supplied register only; no live volume, difficulty or "
                    "ranking data was fetched or claimed."}
