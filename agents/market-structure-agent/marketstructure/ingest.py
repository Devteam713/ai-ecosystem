"""OHLCV ingest: CSV (aliases, # comments, SYNTHETIC label) or JSON list."""
from __future__ import annotations
import csv, io, json
from pathlib import Path

ALIASES = {
    "date": {"date", "time", "timestamp", "datetime", "day", "when"},
    "open": {"open", "o", "opening"},
    "high": {"high", "h", "hi"},
    "low": {"low", "l", "lo"},
    "close": {"close", "c", "adj_close", "adjclose", "price", "last", "last_px"},
    "volume": {"volume", "vol", "v", "qty"},
}
FIELDS = list(ALIASES)

class IngestError(ValueError):
    pass

def _norm(h):
    return str(h).strip().lower().replace(" ", "_").replace("-", "_")

class Dataset:
    def __init__(self, bars, mapping, synthetic, row_count, parse_errors):
        self.bars = bars            # list of dicts, sorted by date if parseable
        self.mapping = mapping      # canonical -> source column or None
        self.synthetic = synthetic
        self.row_count = row_count
        self.parse_errors = parse_errors
    @property
    def invalid_bars(self):
        n = 0
        for b in self.bars:
            if None not in (b.get("high"), b.get("low")) and b["high"] < b["low"]:
                n += 1
            elif b.get("close") is not None and b["close"] <= 0:
                n += 1
        return n
    def coverage(self):
        dates = [b["date"] for b in self.bars if b.get("date")]
        return {
            "bars": len(self.bars), "rows_read": self.row_count,
            "parse_errors": self.parse_errors,
            "invalid_ohlc_bars": self.invalid_bars,
            "date_range": [dates[0], dates[-1]] if dates else None,
            "mapped_fields": {k: v for k, v in self.mapping.items() if v},
            "missing_fields": [k for k, v in self.mapping.items() if not v],
            "synthetic_sample": self.synthetic,
            "data_label": ("SYNTHETIC SAMPLE DATA - generated example bars, "
                           "not Erik's or any real instrument's data"
                           if self.synthetic else
                           "user-supplied data (provenance not verified)"),
        }
    def closes(self):
        return [b["close"] for b in self.bars if b.get("close") is not None]

def _rows_from_text(text, suffix):
    synthetic = "SYNTHETIC" in text[:2000].upper()
    if suffix == ".json":
        data = json.loads(text)
        if isinstance(data, dict):
            synthetic = synthetic or bool(data.get("_synthetic") or data.get("synthetic"))
            data = data.get("bars") or data.get("data") or []
        if not isinstance(data, list) or not data:
            raise IngestError("JSON input must be a non-empty list of bar objects")
        return data, synthetic
    lines = [ln for ln in text.splitlines() if not ln.lstrip().startswith("#")]
    if not lines:
        raise IngestError("empty CSV")
    delim = max([",", ";", "\t", "|"], key=lambda d: lines[0].count(d))
    reader = csv.DictReader(io.StringIO("\n".join(lines)), delimiter=delim)
    if not reader.fieldnames:
        raise IngestError("CSV has no header row")
    return list(reader), synthetic

def load_dataset(path, map_override=None):
    p = Path(path)
    if not p.exists():
        raise IngestError(f"file not found: {path}")
    try:
        rows, synthetic = _rows_from_text(p.read_text(encoding="utf-8-sig"),
                                          p.suffix.lower())
    except json.JSONDecodeError as e:
        raise IngestError(f"invalid JSON: {e}") from e
    if not rows:
        raise IngestError("no data rows")
    headers = {_norm(h): h for h in rows[0].keys() if h is not None}
    mapping = {}
    for field, aliases in ALIASES.items():
        mapping[field] = next((headers[a] for a in aliases if a in headers), None)
    if map_override:
        for pair in str(map_override).split(","):
            if "=" not in pair:
                raise IngestError(f"bad --map entry {pair!r}, expected field=column")
            field, col = [s.strip() for s in pair.split("=", 1)]
            if field not in ALIASES:
                raise IngestError(f"unknown field {field!r}; fields: {FIELDS}")
            if _norm(col) not in headers:
                raise IngestError(f"column {col!r} not in file; columns: {list(headers.values())}")
            mapping[field] = headers[_norm(col)]
    if not mapping["close"]:
        raise IngestError(f"no close column found; columns: {list(headers.values())} "
                          "(use --map close=<column>)")
    bars, errors = [], 0
    for row in rows:
        bar = {}
        for field, col in mapping.items():
            raw = row.get(col) if col else None
            if field == "date":
                bar["date"] = str(raw).strip()[:19] if raw not in (None, "") else None
            elif raw in (None, ""):
                bar[field] = None
            else:
                try:
                    bar[field] = float(str(raw).replace(",", "").replace("$", ""))
                except ValueError:
                    bar[field] = None; errors += 1
        if bar.get("close") is not None:
            bars.append(bar)
    if not bars:
        raise IngestError("no rows with a parseable close price")
    if all(b.get("date") for b in bars):
        bars.sort(key=lambda b: b["date"])
    return Dataset(bars, mapping, synthetic, len(rows), errors)
