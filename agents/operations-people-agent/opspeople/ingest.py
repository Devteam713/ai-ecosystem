"""Ingest user-supplied CSV/JSON. Stdlib only, no network/connectors.

Coverage before conclusions: every loader reports rows, columns, mapped
canonical fields and missing fields. A `# SYNTHETIC` CSV comment or a JSON
top-level {"synthetic": true} / "_label" containing SYNTHETIC labels the
dataset synthetic in every output that uses it.
"""
from __future__ import annotations

import csv
import io
import json
import re
from datetime import date, datetime
from pathlib import Path


class IngestError(ValueError):
    pass


def _norm(key: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", str(key).strip().lower()).strip("_")


def parse_number(value):
    """'$1,200.50' -> 1200.5, '(50)' -> -50, '25%' -> 25.0, junk -> None."""
    if value is None or isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        return float(value)
    s = str(value).strip()
    if not s or s.lower() in {"n/a", "na", "none", "null", "-", "unavailable"}:
        return None
    neg = s.startswith("(") and s.endswith(")")
    s = s.strip("()").replace("$", "").replace(",", "").rstrip("%").strip()
    try:
        n = float(s)
    except ValueError:
        return None
    return -n if neg else n


def parse_date(value):
    if value is None:
        return None
    if isinstance(value, date) and not isinstance(value, datetime):
        return value
    s = str(value).strip()
    for fmt in ("%Y-%m-%d", "%Y/%m/%d", "%m/%d/%Y", "%m-%d-%Y",
                "%Y-%m-%dT%H:%M:%S", "%Y-%m-%d %H:%M:%S"):
        try:
            return datetime.strptime(s[:19] if "T" in fmt or " " in fmt else s,
                                     fmt).date()
        except ValueError:
            continue
    return None


def parse_bool(value):
    if isinstance(value, bool):
        return value
    if value is None:
        return None
    s = str(value).strip().lower()
    if s in {"true", "yes", "y", "1", "done", "complete", "completed"}:
        return True
    if s in {"false", "no", "n", "0", "pending", "open", "todo", "in_progress",
             "in progress", "blocked"}:
        return False
    return None


class Dataset:
    def __init__(self, rows, columns, synthetic, source):
        self.rows = rows            # list[dict] raw values, normalized keys
        self.columns = columns      # normalized column names, file order
        self.synthetic = synthetic
        self.source = source

    @property
    def row_count(self):
        return len(self.rows)


def load_rows(path) -> Dataset:
    p = Path(path)
    if not p.exists():
        raise IngestError(f"file not found: {path}")
    text = p.read_text(encoding="utf-8-sig")
    if p.suffix.lower() == ".json" or text.lstrip()[:1] in "[{":
        try:
            data = json.loads(text)
        except json.JSONDecodeError as e:
            raise IngestError(f"invalid JSON in {path}: {e}") from e
        synthetic = False
        records = data
        if isinstance(data, dict):
            synthetic = bool(data.get("synthetic")) or \
                "synthetic" in str(data.get("_label", "")).lower()
            for key in ("records", "data", "rows", "items"):
                if isinstance(data.get(key), list):
                    records = data[key]
                    break
            else:
                records = [data]
        if not isinstance(records, list) or \
                not all(isinstance(r, dict) for r in records):
            raise IngestError("JSON must be a list of objects or "
                              "{records|data|rows|items: [...]}")
        rows, columns = [], []
        for r in records:
            row = {}
            for k, v in r.items():
                nk = _norm(k)
                row[nk] = v
                if nk not in columns:
                    columns.append(nk)
            rows.append(row)
        return Dataset(rows, columns, synthetic, str(path))
    # CSV (sniff delimiter, skip # comment lines, note SYNTHETIC label)
    synthetic = False
    lines = []
    for line in text.splitlines():
        if line.lstrip().startswith("#"):
            if "synthetic" in line.lower():
                synthetic = True
            continue
        lines.append(line)
    if not lines:
        raise IngestError(f"empty file: {path}")
    try:
        dialect = csv.Sniffer().sniff("\n".join(lines[:5]),
                                      delimiters=",;\t|")
    except csv.Error:
        dialect = csv.excel
    reader = csv.DictReader(io.StringIO("\n".join(lines)), dialect=dialect)
    if not reader.fieldnames:
        raise IngestError(f"no header row in {path}")
    columns = [_norm(c) for c in reader.fieldnames if c and c.strip()]
    rows = []
    for raw in reader:
        if raw is None or all(v is None or str(v).strip() == ""
                               for v in raw.values()):
            continue
        rows.append({_norm(k): v for k, v in raw.items() if k and k.strip()})
    return Dataset(rows, columns, synthetic, str(path))


def load_json(path):
    """Structured JSON (SOP runs/templates, PTO calendar) kept as-is."""
    p = Path(path)
    if not p.exists():
        raise IngestError(f"file not found: {path}")
    try:
        data = json.loads(p.read_text(encoding="utf-8-sig"))
    except json.JSONDecodeError as e:
        raise IngestError(f"invalid JSON in {path}: {e}") from e
    return data


def is_synthetic_json(data) -> bool:
    return isinstance(data, dict) and (
        bool(data.get("synthetic")) or
        "synthetic" in str(data.get("_label", "")).lower())


def map_rows(ds: Dataset, aliases: dict) -> tuple[list[dict], dict]:
    """aliases: canonical -> [accepted normalized column names, priority order].
    Returns (rows with canonical keys, coverage dict)."""
    mapping = {}
    for canonical, names in aliases.items():
        for name in names:
            if name in ds.columns:
                mapping[canonical] = name
                break
    rows = [{c: row.get(col) for c, col in mapping.items()} for row in ds.rows]
    coverage = {
        "source": ds.source,
        "rows": ds.row_count,
        "columns": ds.columns,
        "mapped_fields": mapping,
        "missing_fields": [c for c in aliases if c not in mapping],
        "synthetic_sample": ds.synthetic,
    }
    if ds.synthetic:
        coverage["data_label"] = ("SYNTHETIC SAMPLE DATA - generated example, "
                                  "not Erik's or any real business's records")
    return rows, coverage


def unavailable(reason: str) -> dict:
    return {"value": None, "available": False, "reason": reason}


def available(value, **extra) -> dict:
    return {"value": value, "available": True, **extra}


def r2(x):
    return None if x is None else round(float(x), 2)
