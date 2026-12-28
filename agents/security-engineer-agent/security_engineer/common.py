
"""Shared supplied-data helpers. Defensive only: secret-shaped values are
refused and never echoed (pattern category only); missing data stays
unavailable, never invented. No network access of any kind."""
from __future__ import annotations
import json, re
from datetime import date
from pathlib import Path

UNAVAILABLE = "unavailable"
_PATTERNS = [
    ("private_key_block", re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----")),
    ("aws_access_key", re.compile(r"\b(?:AKIA|ASIA)[0-9A-Z]{16}\b")),
    ("github_token", re.compile(r"\b(?:ghp|gho|ghu|ghs|ghr)_[A-Za-z0-9]{20,}\b|\bgithub_pat_[A-Za-z0-9_]{20,}\b")),
    ("api_key_prefix", re.compile(r"\bsk-(?:ant-|proj-)?[A-Za-z0-9_-]{16,}\b")),
    ("slack_token", re.compile(r"\bxox[baprs]-[A-Za-z0-9-]{10,}\b")),
    ("jwt", re.compile(r"\beyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\b")),
    ("bearer_token", re.compile(r"(?i)\bbearer\s+[A-Za-z0-9._~+/=-]{16,}")),
    ("credential_assignment", re.compile(r"(?i)\b(?:password|passwd|pwd|secret|api[_-]?key|access[_-]?token|private[_-]?key|client[_-]?secret)\s*[:=]\s*\S+")),
]
_SECRET_FIELD = re.compile(r"(?i)(password|passwd|secret|api[_-]?key|access[_-]?token|private[_-]?key|credential|seed[_-]?phrase|mnemonic)")

class IngestError(Exception):
    pass

def secret_shape(value):
    if not isinstance(value, str) or not value:
        return None
    for name, pat in _PATTERNS:
        if pat.search(value):
            return name
    return None

def contains_secret(obj):
    """Category if any nested key/value is secret-shaped, else None.
    The offending value is never returned."""
    if isinstance(obj, dict):
        for k, v in obj.items():
            if _SECRET_FIELD.search(str(k)) and v not in (None, "", False):
                return "secret_named_field"
            cat = contains_secret(v)
            if cat:
                return cat
    elif isinstance(obj, (list, tuple)):
        for v in obj:
            cat = contains_secret(v)
            if cat:
                return cat
    elif isinstance(obj, str):
        return secret_shape(obj)
    return None

def load_supplied(path):
    """Return (data, synthetic_bool). Clean errors, no content echoed."""
    p = Path(path)
    if not p.is_file():
        raise IngestError("file not found: " + str(path))
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
    except Exception:
        raise IngestError("invalid JSON in supplied file")
    if not isinstance(data, (dict, list)):
        raise IngestError("supplied JSON must be an object or a list")
    synthetic = False
    if isinstance(data, dict):
        synthetic = bool(data.get("synthetic")) or "SYNTHETIC" in str(data.get("note", "")).upper()
    return data, synthetic

def rows_from(data, keys):
    if isinstance(data, list):
        return data
    for k in keys:
        if isinstance(data.get(k), list):
            return data[k]
    return []

def clean_rows(rows):
    """Split supplied rows into (accepted dicts, refused categories, invalid count)."""
    accepted, refused, invalid = [], [], 0
    for r in rows:
        if not isinstance(r, dict):
            invalid += 1
            continue
        cat = contains_secret(r)
        if cat:
            refused.append(cat)
        else:
            accepted.append(r)
    return accepted, refused, invalid

def parse_date(value):
    if not isinstance(value, str) or not value.strip():
        return None
    try:
        return date.fromisoformat(value.strip()[:10])
    except ValueError:
        return None

def text(row, *names):
    for n in names:
        v = row.get(n)
        if isinstance(v, str) and v.strip():
            return v.strip()
        if isinstance(v, (int, float)) and not isinstance(v, bool):
            return str(v)
    return None

def num(value):
    if isinstance(value, bool) or value is None:
        return None
    if isinstance(value, (int, float)):
        return float(value)
    if isinstance(value, str):
        try:
            return float(value.strip().rstrip("%"))
        except ValueError:
            return None
    return None

def pct(value):
    """0-100 percentage; a 0-1 fraction is scaled and that is the caller's
    documented rule. Out of range -> None (unavailable)."""
    v = num(value)
    if v is None:
        return None
    if 0 <= v <= 1:
        return round(v * 100, 2)
    if 1 < v <= 100:
        return round(v, 2)
    return None

def boolean(value):
    if isinstance(value, bool):
        return value
    if isinstance(value, str):
        low = value.strip().lower()
        if low in ("true", "yes", "y", "1"):
            return True
        if low in ("false", "no", "n", "0"):
            return False
    return None

SEVERITIES = ["critical", "high", "medium", "low", "info"]
SEVERITY_WEIGHT = {"critical": 40, "high": 25, "medium": 12, "low": 5, "info": 1}
_SEV_ALIASES = {"crit": "critical", "severe": "critical", "med": "medium",
                "moderate": "medium", "informational": "info", "none": "info"}

def severity(value):
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        # CVSS-like 0-10 supplied score, mapped by standard bands.
        if 9 <= value <= 10: return "critical"
        if 7 <= value < 9: return "high"
        if 4 <= value < 7: return "medium"
        if 0 < value < 4: return "low"
        if value == 0: return "info"
        return None
    if not isinstance(value, str):
        return None
    low = value.strip().lower()
    if low in SEVERITIES:
        return low
    return _SEV_ALIASES.get(low)

def coverage(rows, fields):
    """fields: {canonical: (aliases...)} -> present/missing counts per field."""
    out = {}
    for canon, aliases in fields.items():
        present = sum(1 for r in rows if any(r.get(a) not in (None, "") for a in aliases))
        out[canon] = {"present": present, "missing": len(rows) - present}
    return out

def counts(values):
    out = {}
    for v in values:
        out[v] = out.get(v, 0) + 1
    return dict(sorted(out.items()))
