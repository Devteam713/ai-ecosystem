"""Ingest user-supplied OHLCV bars from CSV (or JSON) with schema mapping.

Canonical fields: date, open, high, low, close, volume, implied_vol
(decimal, e.g. 0.25) and implied_vol_pct (percent, e.g. 25).  A field that
cannot be mapped stays absent -- downstream estimators report it
unavailable, never guess.  No network, no market-data feed: the gate to
real numbers is Erik supplying an OHLCV export.
"""
from __future__ import annotations

import csv
import io
import json
import re
from dataclasses import dataclass, field
from datetime import date, datetime
from pathlib import Path

CANONICAL = ("date", "open", "high", "low", "close", "volume",
             "implied_vol", "implied_vol_pct")

ALIASES: dict[str, tuple[str, ...]] = {
    "date": ("date", "time", "timestamp", "datetime", "day", "bar_date"),
    "open": ("open", "o", "open_price"),
    "high": ("high", "h", "high_price"),
    "low": ("low", "l", "low_price"),
    "close": ("close", "c", "close_price", "adj_close", "adjusted_close",
              "price", "last"),
    "volume": ("volume", "vol", "qty", "quantity", "shares_traded"),
    "implied_vol": ("implied_vol", "implied_volatility", "iv"),
    "implied_vol_pct": ("implied_vol_pct", "implied_volatility_pct",
                        "iv_pct", "iv_percent"),
}

_NUMERIC = ("open", "high", "low", "close", "volume",
            "implied_vol", "implied_vol_pct")
_DATE_FORMATS = ("%Y-%m-%d", "%Y/%m/%d", "%m/%d/%Y", "%d/%m/%Y",
                 "%Y-%m-%d %H:%M:%S", "%Y-%m-%dT%H:%M:%S")


class IngestError(ValueError):
    """Clean, user-facing ingest/mapping error (CLI exit 2)."""


def normalize_header(h: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", str(h).strip().lower()).strip("_")


def detect_mapping(columns: list[str]) -> dict[str, str]:
    by_norm: dict[str, str] = {}
    for col in columns:
        by_norm.setdefault(normalize_header(col), col)
    mapping: dict[str, str] = {}
    used: set[str] = set()
    for canon in CANONICAL:
        for alias in ALIASES[canon]:
            src = by_norm.get(alias)
            if src is not None and src not in used:
                mapping[canon] = src
                used.add(src)
                break
    return mapping


def parse_map_override(text: str | None) -> dict[str, str]:
    if not text:
        return {}
    out: dict[str, str] = {}
    for part in text.split(","):
        part = part.strip()
        if not part:
            continue
        if "=" not in part:
            raise IngestError(f"bad --map entry {part!r}; expected field=column")
        canon, src = (p.strip() for p in part.split("=", 1))
        if canon not in CANONICAL:
            raise IngestError(
                f"unknown field {canon!r} in --map; canonical fields: "
                + ", ".join(CANONICAL))
        if not src:
            raise IngestError(f"empty column for field {canon!r} in --map")
        out[canon] = src
    return out


def parse_number(value) -> float | None:
    if value is None or isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        return float(value)
    s = str(value).strip()
    if not s:
        return None
    neg = s.startswith("(") and s.endswith(")")
    s = s.strip("()").replace("$", "").replace(",", "").replace("%", "").strip()
    try:
        v = float(s)
    except ValueError:
        return None
    return -v if neg else v


def parse_date(value) -> date | None:
    if value is None:
        return None
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    s = str(value).strip()
    if not s:
        return None
    try:
        return datetime.fromisoformat(s.replace("Z", "+00:00")).date()
    except ValueError:
        pass
    for fmt in _DATE_FORMATS:
        try:
            return datetime.strptime(s, fmt).date()
        except ValueError:
            continue
    return None


@dataclass
class Dataset:
    source: str
    columns: list[str]
    mapping: dict[str, str]
    rows: list[dict]                 # canonical values, sorted by date if dated
    parse_errors: dict[str, int] = field(default_factory=dict)
    synthetic: bool = False

    @property
    def row_count(self) -> int:
        return len(self.rows)

    def has(self, canon: str) -> bool:
        return canon in self.mapping and any(
            r.get(canon) is not None for r in self.rows)

    def values(self, canon: str) -> list:
        return [r[canon] for r in self.rows if r.get(canon) is not None]

    def invalid_ohlc_bars(self) -> int:
        n = 0
        for r in self.rows:
            o, h, l, c = (r.get(k) for k in ("open", "high", "low", "close"))
            present = [v for v in (o, h, l, c) if v is not None]
            if any(v <= 0 for v in present):
                n += 1
            elif h is not None and l is not None and h < l:
                n += 1
            elif h is not None and any(v is not None and v > h
                                       for v in (o, c)):
                n += 1
            elif l is not None and any(v is not None and v < l
                                       for v in (o, c)):
                n += 1
        return n

    def coverage(self) -> dict:
        dates = self.values("date")
        dupes = len(dates) - len(set(dates))
        return {
            "source": self.source,
            "synthetic_sample": self.synthetic,
            "rows": self.row_count,
            "columns": self.columns,
            "mapping": dict(self.mapping),
            "mapped_fields": sorted(self.mapping),
            "missing_fields": [c for c in CANONICAL if c not in self.mapping],
            "unmapped_columns": [c for c in self.columns
                                 if c not in self.mapping.values()],
            "parse_errors": dict(self.parse_errors),
            "invalid_ohlc_bars": self.invalid_ohlc_bars(),
            "duplicate_dates": dupes,
            "date_range": ({"min": min(dates).isoformat(),
                            "max": max(dates).isoformat()} if dates else None),
            "sorted_by_date": bool(dates),
        }


def _normalize(raw_rows, columns, source, override, synthetic) -> Dataset:
    mapping = detect_mapping(columns)
    for canon, src in override.items():
        if src not in columns:
            raise IngestError(
                f"--map {canon}={src}: column {src!r} not in data; "
                f"columns are: {', '.join(columns)}")
        for other, other_src in list(mapping.items()):
            if other_src == src and other != canon:
                del mapping[other]
        mapping[canon] = src
    rows: list[dict] = []
    errors: dict[str, int] = {}
    for raw in raw_rows:
        row: dict = {}
        for canon, src in mapping.items():
            v = raw.get(src)
            parsed = parse_date(v) if canon == "date" else parse_number(v)
            if parsed is None and v not in (None, ""):
                errors[canon] = errors.get(canon, 0) + 1
            row[canon] = parsed
        rows.append(row)
    if any(r.get("date") is not None for r in rows):
        # Undated rows (parse failures) sort last, keeping input order.
        rows.sort(key=lambda r: (r.get("date") is None, r.get("date")))
    return Dataset(source=source, columns=columns, mapping=mapping,
                   rows=rows, parse_errors=errors, synthetic=synthetic)


def _read_csv(text: str) -> tuple[list[dict], list[str], bool]:
    synthetic = False
    lines = []
    for line in text.splitlines():
        if line.lstrip().startswith("#"):
            if "SYNTHETIC" in line.upper():
                synthetic = True
            continue
        lines.append(line)
    if not lines:
        raise IngestError("CSV file has no header row")
    try:
        dialect = csv.Sniffer().sniff("\n".join(lines[:5]),
                                      delimiters=",;\t|")
    except csv.Error:
        dialect = csv.excel
    reader = csv.DictReader(io.StringIO("\n".join(lines)), dialect=dialect)
    if not reader.fieldnames:
        raise IngestError("CSV file has no header row")
    columns = [c.strip() for c in reader.fieldnames if c and c.strip()]
    rows = [{(k.strip() if k else k): v for k, v in r.items() if k}
            for r in reader if any(v not in (None, "") for v in r.values())]
    return rows, columns, synthetic


def _read_json(text: str) -> tuple[list[dict], list[str], bool]:
    try:
        data = json.loads(text)
    except json.JSONDecodeError as e:
        raise IngestError(f"invalid JSON: {e}") from e
    synthetic = False
    if isinstance(data, dict):
        synthetic = bool(data.get("synthetic"))
        for key in ("records", "data", "rows", "bars", "items"):
            if isinstance(data.get(key), list):
                data = data[key]
                break
        else:
            data = [data]
    if not isinstance(data, list) or not all(isinstance(r, dict) for r in data):
        raise IngestError("JSON must be a list of objects, or an object with "
                          "a records/data/rows/bars list")
    columns: list[str] = []
    for r in data:
        for k in r:
            if k not in columns:
                columns.append(k)
    return data, columns, synthetic


def load_dataset(path: str | Path,
                 map_override: dict[str, str] | str | None = None) -> Dataset:
    p = Path(path)
    if not p.is_file():
        raise IngestError(f"file not found: {path}")
    override = (parse_map_override(map_override)
                if isinstance(map_override, str) else (map_override or {}))
    text = p.read_text(encoding="utf-8-sig")
    if p.suffix.lower() == ".json" or text.lstrip()[:1] in "[{":
        raw, columns, synthetic = _read_json(text)
    else:
        raw, columns, synthetic = _read_csv(text)
    if not raw:
        raise IngestError(f"no data rows in {path}")
    return _normalize(raw, columns, str(path), override, synthetic)
