"""Source quality scoring rubric: transparent, component by component.

Every component names what it looked for; a missing input scores 0 and
says unavailable -- it is never assumed. This scores the *signals
present in the supplied copy* (declared type, author, date, ...), not
the truth of the source: a well-labeled source can still be wrong,
which is what contradiction flagging is for.
"""
from __future__ import annotations

import re

from .sources import Source

# Declared-type points (of 30). Matched case-insensitively, first hit wins.
TYPE_POINTS = [
    (("peer-reviewed", "peer reviewed", "journal", "academic"), 30),
    (("government", "official", "regulator", "statistics office"), 25),
    (("news", "newspaper", "wire"), 20),
    (("industry report", "research firm", "consultancy", "survey"), 18),
    (("vendor", "company", "press release", "marketing"), 12),
    (("blog", "opinion", "newsletter"), 8),
    (("social", "forum", "community post"), 3),
]
UNKNOWN_TYPE_POINTS = 5

_DATE_RE = re.compile(r"\b(19|20)\d{2}(-\d{2})?(-\d{2})?\b")
_METHOD_RE = re.compile(
    r"\b(methodology|method|sample of|surveyed|respondents|"
    r"randomi[sz]ed|controlled|dataset|interviews? with)\b", re.I)
_CITATION_RE = re.compile(
    r"(https?://|et al\.|\[\d+\]|doi:|references|bibliography)", re.I)


def _yes(value: str | None) -> bool:
    return (value or "").strip().lower() in ("yes", "true", "y", "1")


def score_source(src: Source) -> dict:
    if not src.available:
        return {"source_id": src.source_id, "available": False,
                "reason": src.reason, "score": None, "grade": None,
                "components": []}
    m = src.metadata
    components = []

    def add(name, points, max_points, basis):
        components.append({"component": name, "points": points,
                           "max": max_points, "basis": basis})

    declared = (m.get("type") or "").lower()
    type_pts, type_basis = UNKNOWN_TYPE_POINTS, \
        "type not declared (unavailable) - unknown-type points"
    for needles, pts in TYPE_POINTS:
        if any(n in declared for n in needles):
            type_pts, type_basis = pts, f"declared type: {m['type']}"
            break
    if _yes(m.get("peer_reviewed")):
        type_pts = max(type_pts, 30)
        type_basis += "; peer_reviewed: yes declared"
    add("source_type", type_pts, 30, type_basis)

    add("named_author", 10 if m.get("author") else 0, 10,
        f"author: {m['author']}" if m.get("author")
        else "no author declared (unavailable)")

    date = m.get("date") or ""
    add("dated", 10 if _DATE_RE.search(date) else 0, 10,
        f"date: {date}" if _DATE_RE.search(date)
        else "no parseable date declared (unavailable)")

    publisher = m.get("publisher") or m.get("source")
    add("named_publisher", 10 if publisher else 0, 10,
        f"publisher: {publisher}" if publisher
        else "no publisher declared (unavailable)")

    if _yes(m.get("primary")):
        add("primary_source", 10, 10, "declared primary source")
    elif (m.get("primary") or "").strip().lower() in ("no", "false"):
        add("primary_source", 5, 10, "declared secondary source")
    else:
        add("primary_source", 0, 10,
            "primary/secondary not declared (unavailable)")

    add("methodology_mentioned", 10 if _METHOD_RE.search(src.text) else 0,
        10, "method/sample language found in text"
        if _METHOD_RE.search(src.text)
        else "no methodology/sample language found")

    cites = len(_CITATION_RE.findall(src.text))
    add("citations_present", 10 if cites >= 2 else 5 if cites == 1 else 0,
        10, f"{cites} citation marker(s) in text")

    words = src.word_count
    depth = 10 if words >= 500 else 7 if words >= 200 else \
        4 if words >= 80 else 2
    add("depth_words", depth, 10, f"{words} words of body text")

    # Components sum to exactly 100 by construction.
    score = sum(c["points"] for c in components)
    grade = ("A" if score >= 80 else "B" if score >= 65 else
             "C" if score >= 50 else "D" if score >= 35 else "F")
    return {"source_id": src.source_id, "available": True,
            "score": score, "grade": grade, "components": components,
            "note": "scores declared/visible signals in the supplied "
                    "copy, not the truth of its claims"}


def score_sources(sources: list[Source]) -> list[dict]:
    return [score_source(s) for s in sources]
