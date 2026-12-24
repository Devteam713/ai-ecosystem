"""OHLCV ingest: user-supplied CSV (or JSON list of objects).

Coverage before conclusions: which canonical fields mapped, which are
missing, how many rows were skipped and why. Missing values are reported
unavailable, never invented or forward-filled. A ``# SYNTHETIC`` comment
line labels the dataset as sample data in every output.
"""
from __future__ import annotations

import csv
import io
import json
import re
from dataclasses import dataclass, field
from datetime import date, datetime
from pathlib import Path

CANONICAL = ("date", "open", "high", "low", "close", "volume")
REQUIRED = ("date", "open", "high", "low", "close")

ALIASES = {
    "date": ("date", "timestamp", "time", "datetime", "day", "bar_date"),
    "open": ("open", "o", "open_price", "opening_price"),
    "high": ("high", "h", "high_price"),
    "low": ("low", "l", "low_price"),
    "close": ("close", "c", "close_price", "closing_price", "price",
              "adj_close", "adjusted_close"),
    "volume": ("volume", "vol", "v", "quantity", "shares", "amount"),
}
# NOTE: adj_close is only used when no plain close column exists, and the
# mapping in coverage says so; adjusted vs unadjusted is never hidden.


class IngestError(ValueError):
    pass


def _norm(header: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", str(header).strip().lower()).strip("_")


def parse_number(value) -> float | None:
    if value is None or isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        return float(value)
    s = str(value).strip().replace(",", "").replace("$", "")
    if s in ("", "-", "n/a", "N/A", "null", "None"):
        return None
    if s.startswith("(") and s.endswith(")"):
        s = "-" + s[1:-1]
    try:
        return float(s)
    except ValueError:
        return None


_DATE_FORMATS = ("%Y-%m-%d", "%Y/%m/%d", "%m/%d/%Y", "%d/%m/%Y",
                 "%Y-%m-%dT%H:%M:%S", "%Y-%m-%d %H:%M:%S",
                 "%Y-%m-%dT%H:%M:%SZ", "%b %d, %Y", "%B %d, %Y")


def parse_date(value) -> date | None:
    if isinstance(value, date) and not isinstance(value, datetime):
        return value
    s = str(value).strip()
    for fmt in _DATE_FORMATS:
        try:
            return datetime.strptime(s, fmt).date()
        except ValueError:
            continue
    try:
        return datetime.fromisoformat(s.replace("Z", "+00:00")).date()
    except ValueError:
        return None


@dataclass
class Bar:
    date: date
    open: float
    high: float
    low: float
    close: float
    volume: float | None = None


@dataclass
class Dataset:
    bars: list[Bar]
    mapping: dict[str, str]
    synthetic: bool = False
    source: str = ""
    rows_seen: int = 0
    skipped: dict[str, int] = field(default_factory=dict)
    warnings: list[str] = field(default_factory=list)

    @property
    def row_count(self) -> int:
        return len(self.bars)

    def coverage(self) -> dict:
        missing = [f for f in CANONICAL if f not in self.mapping]
        return {
            "source": self.source,
            "synthetic_sample": self.synthetic,
            "data_label": ("SYNTHETIC SAMPLE DATA - generated example, not "
                           "real market data" if self.synthetic else
                           "user-supplied data (provenance not verified)"),
            "rows_seen": self.rows_seen,
            "bars_loaded": len(self.bars),
            "rows_skipped": dict(self.skipped),
            "mapped_fields": dict(self.mapping),
            "missing_fields": missing,
            "date_range": ([self.bars[0].date.isoformat(),
                            self.bars[-1].date.isoformat()]
                           if self.bars else None),
            "warnings": list(self.warnings),
        }


def _resolve_mapping(headers: list[str],
                     override: str | None) -> dict[str, str]:
    by_norm = {}
    for h in headers:
        by_norm.setdefault(_norm(h), h)
    mapping: dict[str, str] = {}
    if override:
        for part in override.split(","):
            if "=" not in part:
                raise IngestError(
                    f"bad --map entry {part!r}; expected field=column")
            canon, col = (x.strip() for x in part.split("=", 1))
            if canon not in CANONICAL:
                raise IngestError(
                    f"unknown canonical field {canon!r}; "
                    f"expected one of {', '.join(CANONICAL)}")
            if _norm(col) not in by_norm:
                raise IngestError(
                    f"column {col!r} not found; actual columns: "
                    f"{', '.join(headers)}")
            mapping[canon] = by_norm[_norm(col)]
    used = {_norm(c) for c in mapping.values()}
    for canon in CANONICAL:
        if canon in mapping:
            continue
        for alias in ALIASES[canon]:
            if alias in by_norm and alias not in used:
                mapping[canon] = by_norm[alias]
                used.add(alias)
                break
    missing_required = [f for f in REQUIRED if f not in mapping]
    if missing_required:
        raise IngestError(
            f"missing required OHLCV field(s): "
            f"{', '.join(missing_required)}; actual columns: "
            f"{', '.join(headers)}. Map them with "
            f"--map field=column (e.g. close=last_price).")
    return mapping


def _rows_to_dataset(rows: list[dict], headers: list[str], source: str,
                     synthetic: bool, override: str | None) -> Dataset:
    mapping = _resolve_mapping(headers, override)
    bars: list[Bar] = []
    skipped: dict[str, int] = {}
    warnings: list[str] = []

    def skip(reason: str) -> None:
        skipped[reason] = skipped.get(reason, 0) + 1

    seen_dates: set[date] = set()
    for row in rows:
        d = parse_date(row.get(mapping["date"]))
        if d is None:
            skip("unparseable_date")
            continue
        vals = {f: parse_number(row.get(mapping[f]))
                for f in ("open", "high", "low", "close")}
        if any(v is None for v in vals.values()):
            skip("missing_ohlc_value")
            continue
        if any(v <= 0 for v in vals.values()):
            skip("nonpositive_price")
            continue
        if d in seen_dates:
            skip("duplicate_date")
            continue
        seen_dates.add(d)
        vol = (parse_number(row.get(mapping["volume"]))
               if "volume" in mapping else None)
        if vol is not None and vol < 0:
            vol = None
            warnings.append(f"{d}: negative volume treated as unavailable")
        if vals["high"] < max(vals["open"], vals["close"]) or \
                vals["low"] > min(vals["open"], vals["close"]) or \
                vals["high"] < vals["low"]:
            warnings.append(
                f"{d}: OHLC inconsistency (high/low do not bracket "
                f"open/close); bar kept as supplied, not corrected")
        bars.append(Bar(d, vals["open"], vals["high"], vals["low"],
                        vals["close"], vol))
    bars.sort(key=lambda b: b.date)
    if not bars:
        raise IngestError(
            f"no usable bars in {source} "
            f"({len(rows)} rows seen, skipped: {skipped or 'none'})")
    if "volume" not in mapping:
        warnings.append("volume column absent: volume is unavailable; "
                        "volume-based rules cannot run on this data")
    if len(warnings) > 20:
        warnings = warnings[:20] + [
            f"... and {len(warnings) - 20} more warnings"]
    return Dataset(bars=bars, mapping=mapping, synthetic=synthetic,
                   source=source, rows_seen=len(rows), skipped=skipped,
                   warnings=warnings)


def load_dataset(path: str | Path,
                 map_override: str | None = None) -> Dataset:
    p = Path(path)
    if not p.is_file():
        raise IngestError(f"file not found: {path}")
    text = p.read_text(encoding="utf-8-sig")
    synthetic = any("SYNTHETIC" in line.upper()
                    for line in text.splitlines()
                    if line.lstrip().startswith("#"))
    if p.suffix.lower() == ".json":
        try:
            data = json.loads(text)
        except json.JSONDecodeError as e:
            raise IngestError(f"invalid JSON in {path}: {e}") from e
        if isinstance(data, dict):
            for key in ("records", "data", "rows", "bars"):
                if isinstance(data.get(key), list):
                    synthetic = synthetic or bool(data.get("synthetic"))
                    data = data[key]
                    break
        if not isinstance(data, list) or not data or \
                not all(isinstance(r, dict) for r in data):
            raise IngestError(
                "JSON must be a list of bar objects or "
                "{'records'|'data'|'rows'|'bars': [...]}")
        headers: list[str] = []
        for r in data:
            for k in r:
                if k not in headers:
                    headers.append(k)
        return _rows_to_dataset(data, headers, str(path), synthetic,
                                map_override)
    lines = [ln for ln in text.splitlines()
             if not ln.lstrip().startswith("#")]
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
    headers = [h for h in reader.fieldnames if h is not None]
    return _rows_to_dataset(list(reader), headers, str(path), synthetic,
                            map_override)
