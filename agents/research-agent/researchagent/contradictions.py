"""Contradiction flagging between claims from DIFFERENT sources.

Two mechanical signals, both reported with both citations and left
unresolved for a human -- this module flags, it never adjudicates:
1. opposite direction cues (increase/rise/higher vs decrease/fall/lower)
   on claims about the same topic (keyword Jaccard >= 0.30);
2. materially different percentages on the same topic (absolute gap
   > 2 points AND relative gap > 20%).
Same-source pairs are skipped: a source qualifying itself is context.
Absence of a flag is not proof of agreement -- paraphrases with low
keyword overlap are missed, and that limit is stated in output.
"""
from __future__ import annotations

import re

from .claims import extract_claims, jaccard
from .sources import Source

_UP_RE = re.compile(r"\b(increas\w*|ris\w*|rose|grow\w*|grew|higher|"
                    r"improv\w*|gain\w*|climb\w*)\b", re.I)
_DOWN_RE = re.compile(r"\b(decreas\w*|fall\w*|fell|declin\w*|drop\w*|"
                      r"lower|worsen\w*|shrink\w*|slump\w*)\b", re.I)


def direction(text: str) -> str | None:
    up, down = bool(_UP_RE.search(text)), bool(_DOWN_RE.search(text))
    if up and not down:
        return "up"
    if down and not up:
        return "down"
    return None  # both or neither: no clean direction signal


def _first_percent(claim: dict) -> float | None:
    for n in claim["numbers"]:
        if n["is_percent"]:
            return n["value"]
    return None


def find_contradictions(sources: list[Source],
                        threshold: float = 0.30) -> dict:
    claims = [c for s in sources for c in extract_claims(s)]
    flags = []
    for i, a in enumerate(claims):
        for b in claims[i + 1:]:
            if a["source_id"] == b["source_id"]:
                continue
            overlap = jaccard(set(a["keywords"]), set(b["keywords"]))
            if overlap < threshold:
                continue
            reasons = []
            da, db = direction(a["text"]), direction(b["text"])
            if da and db and da != db:
                reasons.append(
                    f"opposite direction: [{a['source_id']}] says {da}, "
                    f"[{b['source_id']}] says {db}")
            pa, pb = _first_percent(a), _first_percent(b)
            if pa is not None and pb is not None and pa != pb:
                gap = abs(pa - pb)
                rel = gap / max(pa, pb) if max(pa, pb) else 0
                if gap > 2 and rel > 0.20:
                    reasons.append(
                        f"percentage mismatch: [{a['source_id']}] {pa:g}% "
                        f"vs [{b['source_id']}] {pb:g}%")
            if reasons:
                flags.append({
                    "flag_id": f"X{len(flags) + 1}",
                    "status": "unresolved - flagged for human review, "
                              "not adjudicated",
                    "reasons": reasons,
                    "keyword_overlap_jaccard": round(overlap, 3),
                    "claim_a": {"claim_id": a["claim_id"],
                                "claim": a["text"],
                                "citation": f"[{a['source_id']}]",
                                "locator": a["locator"]},
                    "claim_b": {"claim_id": b["claim_id"],
                                "claim": b["text"],
                                "citation": f"[{b['source_id']}]",
                                "locator": b["locator"]},
                })
    return {
        "contradictions_flagged": len(flags),
        "claims_compared": len(claims),
        "method": "cross-source pairs, keyword Jaccard >= 0.30, opposite "
                  "direction cues and/or percentage gap >2pts and >20% "
                  "relative; no flag is not proof of agreement",
        "flags": flags,
    }
