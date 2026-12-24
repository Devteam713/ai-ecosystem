"""Corpus ingest (CSV/JSON: date, text/headline, source) + aggregation."""
from __future__ import annotations
import csv, io, json, statistics
from collections import defaultdict
from pathlib import Path
from .lexicon import score_text

class IngestError(ValueError):
    pass

ALIASES = {"date": {"date", "time", "timestamp", "published", "day"},
           "text": {"text", "headline", "title", "body", "content", "tweet", "post"},
           "source": {"source", "outlet", "publisher", "author", "channel"}}

def _norm(h):
    return str(h).strip().lower().replace(" ", "_").replace("-", "_")

def load_corpus(path):
    p = Path(path)
    if not p.exists():
        raise IngestError(f"file not found: {path}")
    text = p.read_text(encoding="utf-8-sig")
    synthetic = "SYNTHETIC" in text[:2000].upper()
    if p.suffix.lower() == ".json":
        try:
            data = json.loads(text)
        except json.JSONDecodeError as e:
            raise IngestError(f"invalid JSON: {e}") from e
        if isinstance(data, dict):
            synthetic = synthetic or bool(data.get("_synthetic") or data.get("synthetic"))
            data = data.get("documents") or data.get("data") or []
        rows = data if isinstance(data, list) else []
    else:
        lines = [ln for ln in text.splitlines() if not ln.lstrip().startswith("#")]
        if not lines:
            raise IngestError("empty CSV")
        delim = max([",", ";", "\t", "|"], key=lambda d: lines[0].count(d))
        rows = list(csv.DictReader(io.StringIO("\n".join(lines)), delimiter=delim))
    if not rows:
        raise IngestError("no documents in file")
    headers = {_norm(h): h for h in rows[0].keys() if h is not None}
    mapping = {f: next((headers[a] for a in al if a in headers), None)
               for f, al in ALIASES.items()}
    if not mapping["text"]:
        raise IngestError(f"no text/headline column; columns: {list(headers.values())}")
    docs, skipped = [], 0
    for row in rows:
        body = row.get(mapping["text"])
        if body in (None, "") or not str(body).strip():
            skipped += 1; continue
        docs.append({
            "date": (str(row.get(mapping["date"])).strip()[:10]
                     if mapping["date"] and row.get(mapping["date"]) else None),
            "text": str(body).strip(),
            "source": (str(row.get(mapping["source"])).strip()
                       if mapping["source"] and row.get(mapping["source"]) else None),
        })
    if not docs:
        raise IngestError("no documents with non-empty text")
    return {"documents": docs, "mapping": mapping, "synthetic": synthetic,
            "rows_read": len(rows), "skipped_empty": skipped}

def _agg(scores):
    if not scores:
        return {"value": None, "available": False, "reason": "no documents"}
    return {"documents": len(scores),
            "index_mean_score": round(statistics.mean(scores), 4),
            "median_score": round(statistics.median(scores), 4),
            "positive_share": round(sum(1 for s in scores if s > 0.15) / len(scores), 4),
            "negative_share": round(sum(1 for s in scores if s < -0.15) / len(scores), 4),
            "neutral_share": round(sum(1 for s in scores if -0.15 <= s <= 0.15) / len(scores), 4)}

def analyze_corpus(corpus, include_documents=False):
    docs = corpus["documents"]
    scored = []
    for d in docs:
        s = score_text(d["text"])
        scored.append({**d, "score": s["score"], "label": s["label"],
                       "hit_count": s["hit_count"]})
    dates = sorted(d["date"] for d in scored if d["date"])
    by_day, by_source = defaultdict(list), defaultdict(list)
    for d in scored:
        if d["date"]:
            by_day[d["date"]].append(d["score"])
        by_source[d["source"] or "(unspecified)"].append(d["score"])
    caveats = []
    if len(scored) < 30:
        caveats.append(f"small corpus ({len(scored)} documents): index is noisy")
    if len(by_source) == 1:
        caveats.append("single source: index reflects that source only")
    if not dates:
        caveats.append("no dates supplied: time series unavailable")
    out = {
        "coverage": {
            "documents_scored": len(scored), "rows_read": corpus["rows_read"],
            "skipped_empty": corpus["skipped_empty"],
            "date_range": [dates[0], dates[-1]] if dates else None,
            "sources": sorted(by_source),
            "mapped_fields": {k: v for k, v in corpus["mapping"].items() if v},
            "missing_fields": [k for k, v in corpus["mapping"].items() if not v],
            "synthetic_sample": corpus["synthetic"],
            "data_label": ("SYNTHETIC SAMPLE DATA - generated example headlines, "
                           "not real news" if corpus["synthetic"] else
                           "user-supplied corpus (provenance not verified)"),
        },
        "aggregate_index": _agg([d["score"] for d in scored]),
        "index_over_time": ([{"date": day, **_agg(by_day[day])}
                             for day in sorted(by_day)] if dates else
                            {"value": None, "available": False,
                             "reason": "no date column/values supplied"}),
        "source_breakdown": {src: _agg(v) for src, v in sorted(by_source.items())},
        "caveats": caveats,
        "method": ("lexicon heuristic; index = mean normalized document score "
                   "in (-1,1) over supplied corpus only"),
        "disclaimer": ("Paper/education only. Heuristic word-count sentiment, "
                       "not ML, no live feed, not a price prediction or signal, "
                       "no advice, no profit promise."),
    }
    if include_documents:
        out["documents"] = scored
    return out
