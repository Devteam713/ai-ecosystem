"""Ingest supplied JSON. Missing/unparsable values stay None and are
reported unavailable downstream, never invented."""
from __future__ import annotations
import json
from datetime import date, datetime, timezone
from pathlib import Path

class IngestError(ValueError):
    """Clean user-facing input error (CLI exit 2)."""

def load_json(path):
    p = Path(path)
    if not p.is_file():
        raise IngestError(f"file not found: {path}")
    try:
        data = json.loads(p.read_text(encoding="utf-8-sig"))
    except json.JSONDecodeError as e:
        raise IngestError(f"invalid JSON: {e}") from e
    if not isinstance(data, dict):
        raise IngestError("JSON must be an object (incident record)")
    return data

def get(row, *names):
    """First non-empty value among alias keys (case-insensitive)."""
    if not isinstance(row, dict):
        return None
    lower = {str(k).strip().lower().replace(" ", "_"): v for k, v in row.items()}
    for n in names:
        v = lower.get(n)
        if v not in (None, "", []):
            return v
    return None

def parse_datetime(v):
    if v is None:
        return None
    if isinstance(v, datetime):
        return v if v.tzinfo else v.replace(tzinfo=timezone.utc)
    s = str(v).strip()
    if not s:
        return None
    try:
        dt = datetime.fromisoformat(s.replace("Z", "+00:00"))
        return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)
    except ValueError:
        pass
    for fmt in ("%Y-%m-%d %H:%M", "%Y/%m/%d %H:%M", "%m/%d/%Y %H:%M"):
        try:
            return datetime.strptime(s, fmt).replace(tzinfo=timezone.utc)
        except ValueError:
            continue
    return None

def parse_date(v):
    if isinstance(v, date) and not isinstance(v, datetime):
        return v
    dt = parse_datetime(v)
    if dt:
        return dt.date()
    s = str(v).strip() if v is not None else ""
    for fmt in ("%Y-%m-%d", "%Y/%m/%d", "%m/%d/%Y"):
        try:
            return datetime.strptime(s, fmt).date()
        except ValueError:
            continue
    return None

def as_list(v):
    if v is None:
        return []
    return v if isinstance(v, list) else [v]

def text(v):
    """Supplied text or None (unavailable). Never fabricates."""
    if v is None:
        return None
    s = str(v).strip()
    return s or None
