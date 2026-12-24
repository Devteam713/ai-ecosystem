"""Ingest: JSON book, or CSVs for positions / returns / equity / P&L."""
from __future__ import annotations
import csv, io, json
from pathlib import Path

class IngestError(ValueError):
    pass

def _read(path):
    p = Path(path)
    if not p.exists():
        raise IngestError(f"file not found: {path}")
    return p, p.read_text(encoding="utf-8-sig")

def load_book(path):
    p, text = _read(path)
    if p.suffix.lower() != ".json":
        raise IngestError("book input must be JSON (see README schema); "
                          "use heat/correlation/drawdown subcommands for CSVs")
    try:
        book = json.loads(text)
    except json.JSONDecodeError as e:
        raise IngestError(f"invalid JSON: {e}") from e
    if not isinstance(book, dict):
        raise IngestError("book JSON must be an object")
    return book

def _csv_rows(text):
    synthetic = "SYNTHETIC" in text[:2000].upper()
    lines = [ln for ln in text.splitlines() if not ln.lstrip().startswith("#")]
    if not lines:
        raise IngestError("empty CSV")
    delim = max([",", ";", "\t", "|"], key=lambda d: lines[0].count(d))
    rows = list(csv.DictReader(io.StringIO("\n".join(lines)), delimiter=delim))
    if not rows:
        raise IngestError("no data rows")
    return rows, synthetic

def _f(v):
    try:
        return float(str(v).replace(",", "").replace("$", "").replace("%", ""))
    except (TypeError, ValueError):
        return None

def load_positions_csv(path):
    _, text = _read(path)
    rows, synthetic = _csv_rows(text)
    positions = []
    for r in rows:
        low = {str(k).strip().lower(): v for k, v in r.items() if k}
        positions.append({
            "symbol": low.get("symbol") or low.get("ticker"),
            "side": low.get("side"),
            "entry": _f(low.get("entry") or low.get("entry_price")),
            "stop": _f(low.get("stop") or low.get("stop_loss")),
            "qty": _f(low.get("qty") or low.get("quantity") or low.get("shares")),
        })
    return positions, synthetic

def load_returns_csv(path):
    """Wide format: date,SYM1,SYM2,... with decimal returns."""
    _, text = _read(path)
    rows, synthetic = _csv_rows(text)
    symbols = [h for h in rows[0] if h and h.strip().lower() not in ("date", "time")]
    if len(symbols) < 2:
        raise IngestError("returns CSV needs date + at least 2 symbol columns")
    return {s: [_f(r.get(s)) for r in rows] for s in symbols}, synthetic

def load_series_csv(path, value_names):
    _, text = _read(path)
    rows, synthetic = _csv_rows(text)
    out = []
    for r in rows:
        low = {str(k).strip().lower(): v for k, v in r.items() if k}
        val = next((_f(low[n]) for n in value_names if low.get(n) not in (None, "")), None)
        out.append((str(low.get("date") or "")[:10] or None, val))
    return out, synthetic
