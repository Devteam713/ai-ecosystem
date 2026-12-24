"""Relevance ranking (TF-IDF-lite) and token-budgeted context packs."""
from __future__ import annotations

import math
import re
from collections import Counter
from datetime import datetime, timezone

from .redact import redact
from .signals import Store, enrich, find_conflicts, iso, visible_signals

STOP = set("the a an and or of to in for on with is are be this that it as at by from".split())


def estimate_tokens(text: str) -> int:
    """Word/punctuation-aware estimator (same convention as project-memory-agent).

    Alphabetic runs cost 1 + max(0, len-4)//4, digit runs split into
    <=3-digit chunks, each punctuation/symbol costs 1. Labeled estimate:
    consistent for before/after comparison, not a vendor tokenizer.
    """
    if not text:
        return 0
    count = 0
    for tok in re.findall(r"[A-Za-z]+|[0-9]+|[^\sA-Za-z0-9]", text):
        if tok[0].isalpha():
            count += 1 + max(0, len(tok) - 4) // 4
        elif tok[0].isdigit():
            count += (len(tok) + 2) // 3
        else:
            count += 1
    return max(1, count)


def _tokens(text: str) -> list[str]:
    return [t for t in re.findall(r"[a-z0-9_./-]+", text.lower())
            if len(t) >= 3 and t not in STOP]


def _doc_counts(sig: dict) -> Counter:
    counts = Counter()
    for tok in _tokens(sig.get("title", "")):
        counts[tok] += 3
    for tok in _tokens(sig.get("kind", "") + " " + sig.get("source", "")):
        counts[tok] += 2
    meta_text = " ".join(str(v) for v in sig.get("meta", {}).values())
    for tok in _tokens(sig.get("text", "") + " " + meta_text):
        counts[tok] += 1
    return counts


def rank(signals: list[dict], query: str) -> dict:
    """TF-IDF cosine over signals; stale signals are down-weighted x0.5.

    Returns ranked results plus explicit gaps (query terms nothing covers),
    so a miss is reported, never silent.
    """
    q_terms = _tokens(query)
    docs = [_doc_counts(s) for s in signals]
    n = len(signals)
    df = Counter()
    for d in docs:
        df.update(d.keys())

    def idf(term):
        return math.log((n + 1) / (df.get(term, 0) + 1)) + 1

    q_vec = {t: idf(t) for t in set(q_terms)}
    q_norm = math.sqrt(sum(v * v for v in q_vec.values())) or 1.0
    results = []
    for sig, counts in zip(signals, docs):
        dot, norm_sq = 0.0, 0.0
        for term, tf in counts.items():
            w = (1 + math.log(tf)) * idf(term)
            norm_sq += w * w
            if term in q_vec:
                dot += w * q_vec[term]
        score = dot / (q_norm * (math.sqrt(norm_sq) or 1.0)) if dot else 0.0
        if sig.get("stale"):
            score *= 0.5
        if score > 0:
            results.append({"signal": sig, "score": round(score, 4),
                            "low_confidence": score < 0.08})
    results.sort(key=lambda r: (-r["score"], r["signal"]["id"]))
    covered = set()
    for d in docs:
        covered.update(d.keys())
    gaps = [{"type": "no_signal_for_term", "term": t}
            for t in dict.fromkeys(q_terms) if t not in covered]
    if not results:
        gaps.append({"type": "empty_result",
                     "note": "no enabled signal matches; ingest or enable a source"})
    return {"results": results, "gaps": gaps}


def render(sig: dict) -> str:
    state = f"STALE age={int(sig['age_seconds'])}s ttl={sig['ttl_seconds']}s" \
        if sig.get("stale") else f"fresh age={int(max(sig['age_seconds'], 0))}s"
    crit = " critical" if sig.get("critical") else ""
    lines = [f"[{sig['id']}] ({sig['kind']}/{sig['source']}{crit}, {state}) {sig['title']}"]
    if sig.get("text"):
        lines.append(sig["text"])
    meta = {k: v for k, v in sig.get("meta", {}).items() if v not in ("", None)}
    if meta:
        lines.append("meta: " + ", ".join(f"{k}={v}" for k, v in sorted(meta.items())))
    return "\n".join(lines)


def context_pack(store: Store, query: str, token_budget: int = 800,
                 now: datetime | None = None) -> dict:
    """Greedily pack ranked signals under budget; report vs full baseline."""
    if token_budget <= 0:
        raise ValueError("token_budget must be positive")
    now = now or datetime.now(timezone.utc)
    enriched = [enrich(s, now) for s in visible_signals(store, now)]
    ranked = rank(enriched, query)
    baseline_text, base_redactions, _ = redact(
        "\n\n".join(render(s) for s in enriched))
    baseline = estimate_tokens(baseline_text)

    packed, used, redactions = [], 0, 0
    for r in ranked["results"]:
        text, n, _ = redact(render(r["signal"]))  # defense-in-depth re-redact
        cost = estimate_tokens(text)
        if packed and used + cost > token_budget:
            continue  # smaller lower-ranked signals may still fit
        packed.append({"id": r["signal"]["id"], "score": r["score"],
                       "stale": bool(r["signal"].get("stale")),
                       "low_confidence": r["low_confidence"], "text": text})
        used += cost
        redactions += n
    saved = baseline - used
    return {
        "query": query, "generated_at": iso(now), "token_budget": token_budget,
        "token_estimate": "word/punct estimator, not a vendor tokenizer",
        "tokens_used": used, "baseline_tokens": baseline,
        "tokens_saved": saved,
        "savings_pct": round(100 * saved / baseline, 1) if baseline else 0.0,
        "packed_ids": [p["id"] for p in packed],
        "stale_in_pack": [p["id"] for p in packed if p["stale"]],
        "signals": packed,
        "pack_text": "\n\n".join(p["text"] for p in packed),
        "gaps": ranked["gaps"],
        "conflicts": find_conflicts(enriched),
        "redactions": redactions,
        "redactions_on_ingest": sum(s.get("redactions", 0) for s in enriched),
    }
