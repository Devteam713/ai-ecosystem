"""Analysis of supplied log files (JSON / JSONL / CSV) -- local file
analysis only. Pattern/keyword counts, rare-value analysis, and time
bucketing over records the operator supplies. No collection, no network,
no live tailing. Secret-shaped values are redacted and never echoed;
IOCs are defanged in output; missing fields are unavailable, not invented.
"""
from __future__ import annotations
import csv
import io
import json
import re
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from .safety import contains_secret, sanitize_text

TIMESTAMP_ALIASES = ("timestamp", "time", "@timestamp", "ts", "datetime",
                     "date", "event_time", "created_at")
MESSAGE_ALIASES = ("message", "msg", "event", "action", "description",
                   "detail", "name")
# Defensive detection keywords counted by default when the operator does
# not supply their own list. Counts only -- no payloads, no instructions.
DEFAULT_KEYWORDS = ("failed", "denied", "error", "blocked", "quarantine",
                    "suspicious", "anomaly", "unauthorized")
MAX_RARE_SHOWN = 25
MAX_TOP_SHOWN = 10


def _normalize_record(rec: dict) -> dict:
    return {str(k).strip().lower(): v for k, v in rec.items()}


def parse_logs(text: str, fmt: str):
    """Return (records, meta). fmt: json | jsonl | csv."""
    synthetic = "synthetic" in text[:2000].lower()
    records, errors = [], []
    if fmt == "json":
        data = json.loads(text)
        if isinstance(data, dict):
            synthetic = synthetic or bool(data.get("synthetic"))
            for key in ("logs", "events", "records", "data", "results"):
                if isinstance(data.get(key), list):
                    data = data[key]
                    break
            else:
                data = [data]
        if not isinstance(data, list):
            raise ValueError("JSON log file must be a list of objects or "
                             "an object with a logs/events/records list")
        raw = data
    elif fmt == "jsonl":
        raw = []
        for i, line in enumerate(text.splitlines(), 1):
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            try:
                raw.append(json.loads(line))
            except json.JSONDecodeError:
                errors.append({"line": i, "error": "invalid JSON line"})
    elif fmt == "csv":
        lines = [ln for ln in text.splitlines()
                 if not ln.lstrip().startswith("#")]
        raw = list(csv.DictReader(io.StringIO("\n".join(lines))))
    else:
        raise ValueError(f"unsupported log format {fmt!r} (json|jsonl|csv)")
    for i, rec in enumerate(raw, 1):
        if not isinstance(rec, dict):
            errors.append({"row": i, "error": "record is not an object"})
            continue
        records.append(_normalize_record(rec))
    meta = {"synthetic": synthetic, "records": len(records),
            "parse_errors": errors}
    return records, meta


def load_logs(path: str):
    p = Path(path)
    if not p.exists():
        raise FileNotFoundError(f"log file not found: {path}")
    suffix = p.suffix.lower()
    fmt = {".json": "json", ".jsonl": "jsonl", ".ndjson": "jsonl",
           ".csv": "csv"}.get(suffix)
    if fmt is None:
        raise ValueError(f"unsupported log file extension {suffix!r} "
                         "(use .json, .jsonl, or .csv)")
    return parse_logs(p.read_text(encoding="utf-8", errors="replace"), fmt)


def _first(rec: dict, aliases):
    for a in aliases:
        v = rec.get(a)
        if v is not None and str(v).strip() != "":
            return v
    return None


def parse_timestamp(value):
    """Parse an ISO-ish timestamp. Returns (aware_datetime_or_None, note).
    Naive timestamps are returned flagged, never silently assumed UTC."""
    if value is None:
        return None, "missing"
    text = str(value).strip()
    try:
        dt = datetime.fromisoformat(text.replace("Z", "+00:00")
                                    .replace("z", "+00:00"))
    except ValueError:
        return None, "unparseable"
    if dt.tzinfo is None:
        return dt, "timezone_missing"
    return dt.astimezone(timezone.utc), "ok"


def analyze_logs(records, keywords=None, bucket="hour", rare_threshold=2,
                 fields=None) -> dict:
    """Keyword counts, rare values, top values, time buckets, coverage."""
    if bucket not in ("hour", "day"):
        raise ValueError("bucket must be 'hour' or 'day'")
    if rare_threshold < 1:
        raise ValueError("rare_threshold must be >= 1")
    kws = [str(k).strip().lower() for k in (keywords or DEFAULT_KEYWORDS)
           if str(k).strip()]
    for kw in kws:
        if contains_secret(kw):
            raise ValueError("a supplied keyword is secret-shaped; refused "
                             "and not echoed")
    total = len(records)
    field_presence: Counter = Counter()
    value_counts: dict[str, Counter] = {}
    keyword_counts: Counter = Counter()
    buckets: Counter = Counter()
    ts_missing = ts_unparseable = ts_naive = 0
    secret_records = 0
    for rec in records:
        blob_parts = []
        rec_has_secret = False
        for key, val in rec.items():
            if val is None or str(val).strip() == "":
                continue
            field_presence[key] += 1
            text = str(val)
            if contains_secret(text):
                rec_has_secret = True
                continue  # never counted/shown verbatim
            blob_parts.append(text.lower())
            value_counts.setdefault(key, Counter())[text] += 1
        if rec_has_secret:
            secret_records += 1
        blob = " ".join(blob_parts)
        for kw in kws:
            if kw in blob:
                keyword_counts[kw] += 1
        dt, note = parse_timestamp(_first(rec, TIMESTAMP_ALIASES))
        if note == "missing":
            ts_missing += 1
        elif note == "unparseable":
            ts_unparseable += 1
        elif note == "timezone_missing":
            ts_naive += 1
            key = (dt.strftime("%Y-%m-%dT%H") if bucket == "hour"
                   else dt.strftime("%Y-%m-%d")) + " (timezone unavailable)"
            buckets[key] += 1
        else:
            key = (dt.strftime("%Y-%m-%dT%H:00Z") if bucket == "hour"
                   else dt.strftime("%Y-%m-%d"))
            buckets[key] += 1
    analyze_fields = fields or sorted(value_counts)
    rare, top = {}, {}
    for field in analyze_fields:
        counter = value_counts.get(field)
        if counter is None:
            rare[field] = {"available": False,
                           "reason": f"field {field!r} absent from supplied logs"}
            top[field] = rare[field]
            continue
        rare_items = [{"value": sanitize_text(v), "count": c}
                      for v, c in sorted(counter.items(),
                                         key=lambda kv: (kv[1], kv[0]))
                      if c <= rare_threshold]
        rare[field] = {"distinct_values": len(counter),
                       "rare_threshold": rare_threshold,
                       "rare_values": rare_items[:MAX_RARE_SHOWN],
                       "rare_values_total": len(rare_items)}
        top[field] = [{"value": sanitize_text(v), "count": c}
                      for v, c in counter.most_common(MAX_TOP_SHOWN)]
    return {
        "records_total": total,
        "coverage": {
            "fields_present": dict(sorted(field_presence.items())),
            "timestamp_missing": ts_missing,
            "timestamp_unparseable": ts_unparseable,
            "timestamp_timezone_missing": ts_naive,
            "records_with_secret_shaped_values_redacted": secret_records,
        },
        "keyword_counts": {kw: keyword_counts.get(kw, 0) for kw in kws},
        "keyword_basis": ("operator-supplied keywords" if keywords
                          else "built-in defensive default keywords"),
        "time_buckets": {"bucket": bucket,
                         "counts": dict(sorted(buckets.items()))},
        "rare_values": rare,
        "top_values": top,
        "limits": ("Counts over supplied records only. A keyword hit or a "
                   "rare value is a lead for the hunter, not proof of "
                   "malicious activity."),
    }
