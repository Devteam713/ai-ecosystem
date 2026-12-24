"""Ingest supplied JSON. A top-level "synthetic": true labels sample data.
Missing/unparsable values stay None and are reported unavailable downstream,
never invented."""
from __future__ import annotations
import json
from datetime import datetime, timezone
from pathlib import Path

class IngestError(ValueError):
    """Clean user-facing input error (CLI exit 2)."""

def parse_number(v):
    if v is None or isinstance(v, bool):
        return None
    if isinstance(v, (int, float)):
        return float(v)
    s = str(v).strip().replace("$", "").replace(",", "").replace("%", "")
    if not s:
        return None
    try:
        return float(s)
    except ValueError:
        return None

def parse_bool(v):
    if isinstance(v, bool):
        return v
    if isinstance(v, str):
        s = v.strip().lower()
        if s in ("true", "yes", "y", "1"):
            return True
        if s in ("false", "no", "n", "0"):
            return False
    return None

def parse_datetime(v):
    """ISO-8601 to aware datetime (naive treated as UTC, labeled by caller data)."""
    if v is None:
        return None
    if isinstance(v, datetime):
        dt = v
    else:
        s = str(v).strip()
        if not s:
            return None
        try:
            dt = datetime.fromisoformat(s.replace("Z", "+00:00"))
        except ValueError:
            return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt

def get(row, *names):
    """First non-empty value among alias keys (case-insensitive)."""
    if not isinstance(row, dict):
        return None
    lower = {str(k).strip().lower().replace(" ", "_"): v for k, v in row.items()}
    for n in names:
        v = lower.get(n)
        if v not in (None, ""):
            return v
    return None

def load_json(path):
    p = Path(path)
    if not p.is_file():
        raise IngestError(f"file not found: {path}")
    try:
        data = json.loads(p.read_text(encoding="utf-8-sig"))
    except json.JSONDecodeError as e:
        raise IngestError(f"invalid JSON: {e}") from e
    if not isinstance(data, dict):
        raise IngestError("JSON input must be an object")
    return {"source": str(path), "synthetic_sample": bool(data.get("synthetic")),
            "data": data}

def coverage(ds):
    return {"source": ds["source"], "synthetic_sample": ds["synthetic_sample"]}

def unavailable(reason):
    return {"value": None, "available": False, "reason": reason}
