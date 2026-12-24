
"""Rank-tracking import: movement computed from supplied CSV/JSON rows."""
from __future__ import annotations
from .ingest import get, parse_number, parse_date, coverage

FIELDS = {"keyword": ("keyword", "query", "term"), "date": ("date", "checked_at"),
          "position": ("position", "rank", "current_rank"),
          "url": ("url", "target_url", "page")}

def rank_movement(ds):
    by_kw, skipped = {}, 0
    for r in ds["rows"]:
        kw, d = get(r, *FIELDS["keyword"]), parse_date(get(r, *FIELDS["date"]))
        pos = parse_number(get(r, *FIELDS["position"]))
        if not kw or d is None or pos is None:
            skipped += 1; continue
        by_kw.setdefault(str(kw), []).append(
            {"date": d.isoformat(), "position": pos, "url": get(r, *FIELDS["url"])})
    keywords = []
    for kw, obs in sorted(by_kw.items()):
        obs.sort(key=lambda o: o["date"])
        first, latest = obs[0], obs[-1]
        keywords.append({
            "keyword": kw, "observations": len(obs),
            "first": first, "latest": latest,
            "best_position": min(o["position"] for o in obs),
            "worst_position": max(o["position"] for o in obs),
            # Positive movement = improved (position number went down).
            "movement": (first["position"] - latest["position"]
                         if len(obs) > 1 else None),
            "movement_note": (None if len(obs) > 1 else
                              "single observation; movement unavailable"),
            "in_top_10_latest": latest["position"] <= 10,
            "history": obs})
    return {"coverage": coverage(ds, FIELDS), "keywords": keywords,
            "skipped_rows": skipped,
            "top_10_latest": sum(1 for k in keywords if k["in_top_10_latest"]),
            "note": "Movement computed from supplied export rows only; "
                    "no live rank checking was performed."}
