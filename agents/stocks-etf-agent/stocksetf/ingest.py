"""Ingest user-supplied CSV/JSON files. No network, no broker, no live feed.

Canonical holdings fields: ticker, shares, price, sector,
annual_dividend_per_share, expense_ratio_pct (in percent units: 0.03 = 0.03%),
asset_type. Price history: date, price (optional ticker). Transactions:
date, ticker, action (buy/sell), shares, price_per_share.
A leading '# SYNTHETIC' comment labels the dataset synthetic in every output.
"""
from __future__ import annotations

import csv
import io
import json
import re
from dataclasses import dataclass, field
from datetime import date, datetime
from pathlib import Path


class IngestError(ValueError):
    pass


ALIASES = {
    "ticker": ["ticker", "symbol", "security", "holding"],
    "shares": ["shares", "quantity", "qty", "units", "share_count"],
    "price": ["price", "current_price", "close", "closing_price",
              "market_price", "last_price", "nav"],
    "sector": ["sector", "industry", "category", "asset_class"],
    "annual_dividend_per_share": [
        "annual_dividend_per_share", "dividend_per_share_annual",
        "annual_dividend", "dividend_per_share", "dps_annual"],
    "expense_ratio_pct": ["expense_ratio_pct", "expense_ratio_percent",
                          "expense_ratio", "er_pct", "fund_expense_pct"],
    "asset_type": ["asset_type", "type", "instrument_type"],
    "date": ["date", "day", "timestamp", "trade_date", "acquired_date"],
    "action": ["action", "side", "transaction_type", "buy_sell"],
    "price_per_share": ["price_per_share", "cost_per_share",
                        "sale_price_per_share", "unit_price", "cost_basis_per_share"],
}
# price_per_share must win over price for transactions; handled by caller order.
NUMERIC = {"shares", "price", "annual_dividend_per_share",
           "expense_ratio_pct", "price_per_share"}


def _norm(h: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", str(h).strip().lower()).strip("_")


def parse_number(v):
    if v is None or isinstance(v, bool):
        return None
    if isinstance(v, (int, float)):
        return float(v)
    s = str(v).strip()
    if not s or s.lower() in {"n/a", "na", "none", "-", "--"}:
        return None
    neg = s.startswith("(") and s.endswith(")")
    s = s.strip("()").replace("$", "").replace(",", "").replace("%", "").strip()
    try:
        x = float(s)
    except ValueError:
        return None
    return -x if neg else x


def parse_date(v):
    if isinstance(v, date):
        return v
    s = str(v).strip()
    for fmt in ("%Y-%m-%d", "%Y/%m/%d", "%m/%d/%Y", "%m-%d-%Y",
                "%Y-%m-%dT%H:%M:%S"):
        try:
            return datetime.strptime(s[:19] if "T" in s else s, fmt).date()
        except ValueError:
            continue
    return None


@dataclass
class Dataset:
    rows: list = field(default_factory=list)
    columns: list = field(default_factory=list)
    mapping: dict = field(default_factory=dict)
    synthetic: bool = False
    parse_errors: int = 0
    source: str = ""

    @property
    def row_count(self):
        return len(self.rows)

    def coverage(self, canonical):
        mapped = [f for f in canonical if f in self.mapping]
        missing = [f for f in canonical if f not in self.mapping]
        return {"source": self.source, "rows": self.row_count,
                "synthetic_sample": self.synthetic,
                "mapped_fields": mapped, "missing_fields": missing,
                "parse_errors": self.parse_errors,
                "columns": self.columns}


def _read_raw(path):
    p = Path(path)
    if not p.exists():
        raise IngestError(f"file not found: {path}")
    text = p.read_text(encoding="utf-8-sig")
    synthetic = "synthetic" in text[:2000].lower() and "#" in text[:2000]
    if p.suffix.lower() == ".json":
        try:
            data = json.loads(text)
        except json.JSONDecodeError as e:
            raise IngestError(f"invalid JSON: {e}") from e
        if isinstance(data, dict):
            for k in ("records", "data", "rows", "holdings"):
                if k in data:
                    synthetic = synthetic or bool(data.get("synthetic"))
                    data = data[k]
                    break
            else:
                raise IngestError("JSON must be a list or contain "
                                  "records/data/rows/holdings")
        if not isinstance(data, list) or not all(
                isinstance(r, dict) for r in data):
            raise IngestError("JSON must be a list of objects")
        return data, synthetic
    lines = [ln for ln in text.splitlines() if not ln.lstrip().startswith("#")]
    if not lines:
        raise IngestError("empty file")
    try:
        dialect = csv.Sniffer().sniff("\n".join(lines[:5]),
                                      delimiters=",;\t|")
    except csv.Error:
        dialect = csv.excel
    reader = csv.DictReader(io.StringIO("\n".join(lines)), dialect=dialect)
    if not reader.fieldnames:
        raise IngestError("no header row")
    return list(reader), synthetic


def load_dataset(path, fields, map_override=None) -> Dataset:
    """fields: canonical fields to map, in priority order."""
    raw, synthetic = _read_raw(path)
    if not raw:
        raise IngestError("no data rows")
    columns = list(raw[0].keys())
    norm_to_col = {_norm(c): c for c in columns}
    mapping = {}
    used = set()
    for f in fields:
        for alias in ALIASES.get(f, [f]):
            col = norm_to_col.get(_norm(alias))
            if col is not None and col not in used:
                mapping[f] = col
                used.add(col)
                break
    if map_override:
        for part in str(map_override).split(","):
            if "=" not in part:
                raise IngestError(f"bad --map entry {part!r}, want field=column")
            f, col = [x.strip() for x in part.split("=", 1)]
            if f not in ALIASES:
                raise IngestError(f"unknown canonical field {f!r}; "
                                  f"known: {sorted(ALIASES)}")
            if col not in columns:
                raise IngestError(f"column {col!r} not in file; "
                                  f"columns: {columns}")
            mapping[f] = col
    rows, errors = [], 0
    for r in raw:
        row = {}
        for f, col in mapping.items():
            v = r.get(col)
            if f in NUMERIC:
                row[f] = parse_number(v)
                if v not in (None, "") and row[f] is None:
                    errors += 1
            elif f == "date":
                row[f] = parse_date(v) if v not in (None, "") else None
                if v not in (None, "") and row[f] is None:
                    errors += 1
            elif f == "ticker":
                row[f] = str(v).strip().upper() if v not in (None, "") else None
            elif f == "action":
                row[f] = str(v).strip().lower() if v not in (None, "") else None
            else:
                row[f] = str(v).strip() if v not in (None, "") else None
        rows.append(row)
    return Dataset(rows=rows, columns=columns, mapping=mapping,
                   synthetic=synthetic, parse_errors=errors,
                   source=str(path))


HOLDING_FIELDS = ["ticker", "shares", "price", "sector",
                  "annual_dividend_per_share", "expense_ratio_pct",
                  "asset_type"]
PRICE_FIELDS = ["date", "ticker", "price"]
TXN_FIELDS = ["date", "ticker", "action", "shares", "price_per_share"]


def load_holdings(path, map_override=None):
    ds = load_dataset(path, HOLDING_FIELDS, map_override)
    for f in ("ticker", "shares", "price"):
        if f not in ds.mapping:
            raise IngestError(f"holdings file missing required field {f!r}; "
                              f"columns: {ds.columns} (use --map)")
    for r in ds.rows:
        if not r.get("ticker") or r.get("shares") is None \
                or r.get("price") is None:
            raise IngestError(f"holding row missing ticker/shares/price: {r}")
        if r["shares"] < 0 or r["price"] < 0:
            raise IngestError(f"negative shares/price not supported: {r}")
    return ds


def load_prices(path, ticker=None, map_override=None):
    """Return (Dataset, [(date, price), ...] sorted, deduped last-wins)."""
    ds = load_dataset(path, PRICE_FIELDS, map_override)
    for f in ("date", "price"):
        if f not in ds.mapping:
            raise IngestError(f"price file missing required field {f!r}; "
                              f"columns: {ds.columns} (use --map)")
    pts = {}
    for r in ds.rows:
        if ticker and r.get("ticker") and r["ticker"] != ticker.upper():
            continue
        if r.get("date") is None or r.get("price") is None:
            continue
        if r["price"] <= 0:
            raise IngestError(f"non-positive price on {r['date']}: {r['price']}")
        pts[r["date"]] = r["price"]
    series = sorted(pts.items())
    if len(series) < 2:
        raise IngestError("need at least 2 dated prices"
                          + (f" for ticker {ticker}" if ticker else ""))
    return ds, series


def load_transactions(path, map_override=None):
    ds = load_dataset(path, TXN_FIELDS, map_override)
    for f in TXN_FIELDS:
        if f not in ds.mapping:
            raise IngestError(f"transactions file missing required field "
                              f"{f!r}; columns: {ds.columns} (use --map)")
    for r in ds.rows:
        if r.get("action") not in ("buy", "sell"):
            raise IngestError(f"action must be buy/sell: {r}")
        if not r.get("ticker") or r.get("date") is None \
                or r.get("shares") is None or r.get("price_per_share") is None:
            raise IngestError(f"transaction row incomplete: {r}")
        if r["shares"] <= 0 or r["price_per_share"] < 0:
            raise IngestError(f"shares must be > 0, price >= 0: {r}")
    ds.rows.sort(key=lambda r: r["date"])
    return ds
