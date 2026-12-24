"""Ingest supplied CSV/JSON only. Missing values stay unavailable, never
invented. PII is masked in outputs; secret-shaped values are refused and
never echoed. Lawful use only: Erik's own matters/assets; no doxxing or
third-party personal-data aggregation."""
from __future__ import annotations
import csv, io, json, re
from datetime import date, datetime
from pathlib import Path

class IngestError(ValueError):
    """Clean user-facing input error (CLI exit 2)."""

_SECRET = [
    re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----"),
    re.compile(r"\bsk-[A-Za-z0-9_-]{16,}\b"),
    re.compile(r"\bgh[pousr]_[A-Za-z0-9]{20,}\b"),
    re.compile(r"\bgithub_pat_[A-Za-z0-9_]{20,}\b"),
    re.compile(r"\bAKIA[0-9A-Z]{16}\b"),
    re.compile(r"\bxox[baprs]-[A-Za-z0-9-]{10,}\b"),
    re.compile(r"\bBearer\s+[A-Za-z0-9._-]{16,}", re.I),
    re.compile(r"\b(api[_-]?key|secret|password|passwd|access[_-]?token|"
               r"private[_-]?key|seed phrase|mnemonic)\s*[:=]\s*\S+", re.I),
]
_HASH_FIELDS = {"sha256", "hash", "evidence_hash", "chain_hash", "prev_hash",
                "previous_hash", "file_hash"}

def _check_secrets(rows):
    for i, row in enumerate(rows, 1):
        for k, v in row.items():
            if str(k).strip().lower() in _HASH_FIELDS or v is None:
                continue
            s = str(v)
            if any(p.search(s) for p in _SECRET):
                raise IngestError(
                    f"secret-shaped value refused (not echoed) in field "
                    f"'{k}' row {i}; remove it and rotate it if it was real")

_EMAIL = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
_SSN = re.compile(r"\b\d{3}-\d{2}-\d{4}\b")
_CARD = re.compile(r"\b(?:\d[ -]?){13,19}\b")
_PHONE = re.compile(r"(?<!\d)(?:\+?1[ .-]?)?(?:\(\d{3}\)|\d{3})[ .-]\d{3}[ .-]\d{4}(?!\d)")
_LONGDIGITS = re.compile(r"\b\d{8,}\b")

def mask_pii(text):
    """Mask email/SSN/card/phone/long account numbers in free text."""
    if text is None:
        return None
    s = str(text)
    s = _EMAIL.sub("***@***", s)
    s = _SSN.sub("***-**-****", s)
    s = _PHONE.sub("***-***-****", s)
    s = _CARD.sub(lambda m: "****" + re.sub(r"\D", "", m.group())[-4:], s)
    s = _LONGDIGITS.sub(lambda m: "****" + m.group()[-4:], s)
    return s

def mask_party(value):
    """Mask a person/party identifier to initials; contacts fully masked."""
    if value in (None, ""):
        return None
    s = str(value).strip()
    if _EMAIL.search(s) or _PHONE.search(s) or _SSN.search(s) or _LONGDIGITS.search(s):
        return mask_pii(s)
    parts = [p for p in re.split(r"\s+", s) if p]
    if not parts:
        return None
    return " ".join(p[0].upper() + "***" for p in parts[:4])

def parse_number(v):
    if v is None or isinstance(v, bool):
        return None
    if isinstance(v, (int, float)):
        return float(v)
    s = str(v).strip().replace("$", "").replace(",", "").replace("%", "")
    s = s.strip("()")
    if str(v).strip().startswith("("):
        s = "-" + s
    if not s:
        return None
    try:
        return float(s)
    except ValueError:
        return None

def parse_date(v):
    if v is None:
        return None
    if isinstance(v, datetime):
        return v.date()
    if isinstance(v, date):
        return v
    s = str(v).strip()
    if not s:
        return None
    try:
        return datetime.fromisoformat(s.replace("Z", "+00:00")).date()
    except ValueError:
        pass
    for fmt in ("%Y-%m-%d", "%Y/%m/%d", "%m/%d/%Y"):
        try:
            return datetime.strptime(s, fmt).date()
        except ValueError:
            continue
    return None

def parse_datetime(v):
    if v is None:
        return None
    if isinstance(v, datetime):
        return v.replace(tzinfo=None)
    d = parse_date(v)
    if d is None:
        return None
    s = str(v).strip()
    try:
        return datetime.fromisoformat(s.replace("Z", "+00:00")).replace(tzinfo=None)
    except ValueError:
        return datetime(d.year, d.month, d.day)

def get(row, *names):
    lower = {str(k).strip().lower().replace(" ", "_"): v for k, v in row.items()}
    for n in names:
        v = lower.get(n)
        if v not in (None, ""):
            return v
    return None

def load_rows(path):
    p = Path(path)
    if not p.is_file():
        raise IngestError(f"file not found: {path}")
    text = p.read_text(encoding="utf-8-sig")
    synthetic = False
    if p.suffix.lower() == ".json" or text.lstrip()[:1] in "[{":
        try:
            data = json.loads(text)
        except json.JSONDecodeError as e:
            raise IngestError(f"invalid JSON: {e}") from e
        if isinstance(data, dict):
            synthetic = bool(data.get("synthetic"))
            for k in ("records", "data", "rows", "items", "evidence", "cases",
                      "transactions", "custody", "deadlines"):
                if isinstance(data.get(k), list):
                    data = data[k]; break
            else:
                data = [data]
        if not isinstance(data, list) or not all(isinstance(r, dict) for r in data):
            raise IngestError("JSON must be a list of objects or {records:[...]}")
        rows = data
    else:
        lines = []
        for line in text.splitlines():
            if line.lstrip().startswith("#"):
                if "SYNTHETIC" in line.upper():
                    synthetic = True
                continue
            lines.append(line)
        if not lines:
            raise IngestError("CSV file has no header row")
        reader = csv.DictReader(io.StringIO("\n".join(lines)))
        if not reader.fieldnames:
            raise IngestError("CSV file has no header row")
        rows = [{(k.strip() if k else k): v for k, v in r.items() if k}
                for r in reader if any(v not in (None, "") for v in r.values())]
    if not rows:
        raise IngestError(f"no data rows in {path}")
    _check_secrets(rows)
    return {"source": str(path), "synthetic_sample": synthetic,
            "rows": rows, "row_count": len(rows)}

def coverage(ds, required):
    present = {}
    for field, aliases in required.items():
        present[field] = sum(1 for r in ds["rows"] if get(r, *aliases) is not None)
    return {"source": ds["source"], "synthetic_sample": ds["synthetic_sample"],
            "rows": ds["row_count"], "field_presence": present,
            "missing_fields": [f for f, n in present.items() if n == 0]}

def unavailable(reason):
    return {"value": None, "available": False, "reason": reason}
