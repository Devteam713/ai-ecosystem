"""Extractive claim extraction and cross-source claim grouping.

Claims are verbatim sentences from supplied sources -- nothing is
paraphrased into existence and no citation is ever invented: every
claim carries the source_id it was copied from plus a locator
(sentence number within that source's body). Grouping is keyword
overlap (Jaccard on content words), a heuristic for 'talking about
the same thing', not semantic understanding -- stated in output.
"""
from __future__ import annotations

import re

from .sources import Source

STOPWORDS = set(
    "the a an and or of to in on for with by at from as is are was were "
    "be been being it its this that these those than then so such into "
    "over under between about after before during per via not no".split())

_CUE_RE = re.compile(
    r"\b(increas\w*|decreas\w*|ris\w*|fall\w*|fell|declin\w*|grow\w*|"
    r"drop\w*|higher|lower|more|less|found|shows?|showed|reported|"
    r"reports|caus\w*|led to|results? in|associated|percent|average|"
    r"median|total|rate|share)\b", re.I)
_NUMBER_RE = re.compile(r"\$?\d[\d,]*(?:\.\d+)?\s*(?:%|percent)?")
_SENTENCE_RE = re.compile(r"[^.!?]+[.!?]")


def content_words(text: str) -> set[str]:
    words = re.findall(r"[a-z][a-z'-]+", text.lower())
    out = set()
    for w in words:
        w = w.strip("'-")
        if len(w) < 3 or w in STOPWORDS:
            continue
        for suffix in ("ing", "edly", "ed", "es", "s"):
            if len(w) > len(suffix) + 3 and w.endswith(suffix):
                w = w[: -len(suffix)]
                break
        out.add(w)
    return out


def extract_numbers(text: str) -> list[dict]:
    numbers = []
    for m in _NUMBER_RE.finditer(text):
        raw = m.group(0).strip()
        is_pct = "%" in raw or "percent" in raw.lower()
        value = float(re.sub(r"[^\d.]", "", raw.replace(",", "")) or 0)
        numbers.append({"raw": raw, "value": value, "is_percent": is_pct})
    return numbers


def split_sentences(text: str) -> list[str]:
    # Drop markdown headings, synthetic banners and list markers so a
    # banner/heading never merges into (and swallows) the first claim.
    kept = [l for l in text.splitlines()
            if not l.lstrip().startswith("#")
            and "synthetic sample" not in l.lower()]
    lines = [re.sub(r"^\s*[-*+>]\s*", "", l) for l in kept]
    joined = " ".join(l.strip() for l in lines if l.strip())
    # Protect decimals and common abbreviations from the splitter.
    joined = re.sub(r"(\d)\.(\d)", r"\1<dot>\2", joined)
    joined = re.sub(r"\b(et al|e\.g|i\.e|Dr|Mr|Mrs|Ms|Prof|vs|approx)\.",
                    r"\1<dot>", joined)
    return [s.strip().replace("<dot>", ".")
            for s in _SENTENCE_RE.findall(joined)]


def extract_claims(src: Source) -> list[dict]:
    """Claim-worthy sentences: 40-320 chars and (contains a number or a
    finding/change cue). Everything else is context, not a claim."""
    if not src.available:
        return []
    claims = []
    for i, sentence in enumerate(split_sentences(src.text), start=1):
        if not (40 <= len(sentence) <= 320):
            continue
        if "synthetic" in sentence.lower():
            continue
        numbers = extract_numbers(sentence)
        if not numbers and not _CUE_RE.search(sentence):
            continue
        claims.append({
            "claim_id": f"{src.source_id}.{len(claims) + 1}",
            "text": sentence,
            "source_id": src.source_id,
            "locator": f"sentence {i} of {src.source_id} body",
            "numbers": numbers,
            "keywords": sorted(content_words(sentence)),
        })
    return claims


def jaccard(a: set, b: set) -> float:
    if not a or not b:
        return 0.0
    return len(a & b) / len(a | b)


def group_claims(claims: list[dict], threshold: float = 0.30) -> list[dict]:
    """Greedy clustering: a claim joins the first group whose seed claim
    shares >= threshold keyword Jaccard with it, else seeds a new group.
    Groups are the rows of the claim/evidence table."""
    groups: list[dict] = []
    for claim in claims:
        words = set(claim["keywords"])
        placed = False
        for g in groups:
            if jaccard(words, g["_seed_words"]) >= threshold:
                g["claims"].append(claim)
                placed = True
                break
        if not placed:
            groups.append({"group_id": f"G{len(groups) + 1}",
                           "_seed_words": words, "claims": [claim]})
    for g in groups:
        seed = g.pop("_seed_words")
        g["topic_keywords"] = sorted(seed)[:8]
        g["source_ids"] = sorted({c["source_id"] for c in g["claims"]})
        g["supporting_sources"] = len(g["source_ids"])
    return groups


def claim_evidence_table(sources: list[Source]) -> dict:
    claims = [c for s in sources for c in extract_claims(s)]
    groups = group_claims(claims)
    return {
        "claims_extracted": len(claims),
        "groups": len(groups),
        "method": "verbatim sentences with a number or finding cue; "
                  "grouped by keyword Jaccard >= 0.30 (heuristic, "
                  "not semantic matching)",
        "table": [
            {"group_id": g["group_id"],
             "topic_keywords": g["topic_keywords"],
             "supporting_sources": g["supporting_sources"],
             "source_ids": g["source_ids"],
             "evidence": [
                 {"claim_id": c["claim_id"], "claim": c["text"],
                  "citation": f"[{c['source_id']}]",
                  "locator": c["locator"], "numbers": c["numbers"]}
                 for c in g["claims"]]}
            for g in groups],
    }
