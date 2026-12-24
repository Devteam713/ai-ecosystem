"""Ingest user-supplied CSV/JSON: transactions, holdings, prices, history.

Prices come only from files/arguments the user supplies - there is no
live feed, no exchange/wallet connection, and no credential handling
(see safety.py). A field that cannot be mapped stays absent; downstream
results report it unavailable, never guessed.
"""
from __future__ import annotations

import csv
import io
import json
import re
from dataclasses import dataclass, field
from datetime import date, datetime
from pathlib import Path

from .safety import SecretRefused, scan_cell, scan_field_name, scan_text

ALIASES: dict[str, tuple[str, ...]] = {
    "date": ("date", "timestamp", "time", "datetime", "trade_date",
             "transaction_date", "created_at", "day"),
    "asset": ("asset", "symbol", "ticker", "coin", "currency", "pair"),
    "side": ("side", "type", "action", "transaction_type", "trade_type"),
    "quantity": ("quantity", "qty", "amount", "units", "volume"),
    "price": ("price", "unit_price", "price_usd", "close", "closing_price",
              "rate", "executed_price"),
    "fee": ("fee", "fees", "commission", "fee_usd", "cost_fee"),
    "avg_cost": ("avg_cost", "average_cost", "cost_per_unit",
                 "avg_buy_price", "average_buy_price"),
    "cost_basis": ("cost_basis", "total_cost", "basis"),
}
_DATE_FORMATS = ("%Y-%m-%d", "%Y/%m/%d", "%m/%d/%Y",
                 "%Y-%m-%d %H:%M:%S", "%Y-%m-%dT%H:%M:%S",
                 "%Y-%m-%dT%H:%M:%SZ", "%Y-%m")


class IngestError(ValueError):
    """Clean, user-facing ingest error (CLI exit 2)."""


def normalize_header(h: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", str(h).strip().lower()).strip("_")


def parse_number(value) -> float | None:
    if value is None or isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        return float(value)
    s = str(value).strip().replace("$", "").replace(",", "")
    if s.startswith("(") and s.endswith(")"):
        s = "-" + s[1:-1]
    if s.endswith("%"):
        s = s[:-1]
    try:
        return float(s)
    except ValueError:
        return None


def parse_date(value) -> date | None:
    if value is None:
        return None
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
class Dataset:
    rows: list[dict] = field(default_factory=list)   # canonical-keyed
    columns: list[str] = field(default_factory=list)
    mapping: dict[str, str] = field(default_factory=dict)
    synthetic: bool = False
    parse_errors: int = 0
    source: str = ""

    @property
    def row_count(self) -> int:
        return len(self.rows)

    def coverage(self) -> dict:
        dates = [r["date"] for r in self.rows if r.get("date")]
        return {
            "source": self.source,
            "rows": self.row_count,
            "synthetic_sample": self.synthetic,
            "mapped_fields": sorted(self.mapping),
            "missing_fields": sorted(set(ALIASES) - set(self.mapping)),
            "parse_errors": self.parse_errors,
            "date_range": ([min(dates).isoformat(), max(dates).isoformat()]
                           if dates else None),
            "price_source": "user-supplied file/argument only; "
                            "no live feed",
            "mode": "PAPER ONLY - no wallet/exchange access",
        }


def _read_raw(path) -> tuple[list[dict], list[str], bool]:
    p = Path(path)
    if not p.is_file():
        raise IngestError(f"file not found: {path}")
    text = p.read_text(encoding="utf-8-sig")
    scan_text(text)  # strong secret shapes, before any parsing
    synthetic = "SYNTHETIC" in text[:2000].upper()
    if p.suffix.lower() == ".json" or text.lstrip().startswith(("{", "[")):
        try:
            data = json.loads(text)
        except json.JSONDecodeError as e:
            raise IngestError(f"invalid JSON in {path}: {e.msg}") from e
        if isinstance(data, dict):
            synthetic = synthetic or bool(data.get("synthetic"))
            for key in ("records", "data", "rows", "transactions",
                        "holdings", "prices"):
                if isinstance(data.get(key), list):
                    data = data[key]
                    break
            else:
                # {"BTC": 65000, ...} price map, or single record
                if data and all(isinstance(v, (int, float))
                                for v in data.values()):
                    data = [{"asset": k, "price": v}
                            for k, v in data.items()]
                else:
                    data = [data]
        if not isinstance(data, list) or not all(
                isinstance(r, dict) for r in data):
            raise IngestError("JSON must be a list of objects or "
                              "{records|data|rows|transactions: [...]}")
        columns: list[str] = []
        for r in data:
            for k in r:
                if k not in columns:
                    columns.append(k)
        return data, columns, synthetic
    lines = [ln for ln in text.splitlines()
             if ln.strip() and not ln.lstrip().startswith("#")]
    if not lines:
        raise IngestError(f"no data rows in {path}")
    try:
        dialect = csv.Sniffer().sniff(lines[0], delimiters=",;\t|")
    except csv.Error:
        dialect = csv.excel
    reader = csv.DictReader(io.StringIO("\n".join(lines)), dialect=dialect)
    rows = [dict(r) for r in reader]
    return rows, list(reader.fieldnames or []), synthetic


def load_dataset(path) -> Dataset:
    raw, columns, synthetic = _read_raw(path)
    for col in columns:
        scan_field_name(col)
    by_norm: dict[str, str] = {}
    for col in columns:
        by_norm.setdefault(normalize_header(col), col)
    mapping: dict[str, str] = {}
    used: set[str] = set()
    for canon, aliases in ALIASES.items():
        for alias in aliases:
            src = by_norm.get(alias)
            if src is not None and src not in used:
                mapping[canon] = src
                used.add(src)
                break
    ds = Dataset(columns=columns, mapping=mapping, synthetic=synthetic,
                 source=str(path))
    for raw_row in raw:
        for value in raw_row.values():  # incl. unmapped columns
            scan_cell(value)
        row: dict = {}
        for canon, src in mapping.items():
            value = raw_row.get(src)
            if canon == "date":
                row[canon] = parse_date(value)
                if value not in (None, "") and row[canon] is None:
                    ds.parse_errors += 1
            elif canon in ("quantity", "price", "fee", "avg_cost",
                           "cost_basis"):
                row[canon] = parse_number(value)
                if value not in (None, "") and row[canon] is None:
                    ds.parse_errors += 1
            elif canon == "asset":
                # BTC/USD, BTC-USD -> BTC (quote currency not converted)
                a = str(value).strip().upper() if value else ""
                row[canon] = re.split(r"[/\-_]", a)[0] if a else None
            elif canon == "side":
                row[canon] = (str(value).strip().lower()
                              if value else None)
            else:
                row[canon] = value
        ds.rows.append(row)
    return ds


def parse_assignments(text: str, what: str) -> dict[str, float]:
    """Parse 'BTC=65000,ETH=3200' (prices/values/targets)."""
    scan_text(text or "", mnemonic=True)
    out: dict[str, float] = {}
    for part in (text or "").split(","):
        part = part.strip()
        if not part:
            continue
        if "=" not in part:
            raise IngestError(f"{what}: expected ASSET=value, got "
                              f"{part!r}")
        asset, _, num = part.partition("=")
        value = parse_number(num)
        if value is None or not asset.strip():
            raise IngestError(f"{what}: bad entry {part!r}")
        out[asset.strip().upper()] = value
    if not out:
        raise IngestError(f"{what}: no ASSET=value entries given")
    return out


def load_prices(path=None, assignments: str = "") -> dict[str, float]:
    """Current prices from a user file and/or ASSET=price assignments.
    Assignments win. Empty dict means prices were not supplied."""
    prices: dict[str, float] = {}
    if path:
        ds = load_dataset(path)
        for row in ds.rows:
            if row.get("asset") and row.get("price") is not None:
                if row["price"] <= 0:
                    raise IngestError(
                        f"price for {row['asset']} must be > 0")
                prices[row["asset"]] = row["price"]  # last row wins
        if not prices:
            raise IngestError(f"no asset/price rows found in {path}")
    if assignments:
        prices.update(parse_assignments(assignments, "prices"))
        for asset, value in prices.items():
            if value <= 0:
                raise IngestError(f"price for {asset} must be > 0")
    return prices


def price_series(ds: Dataset, asset: str | None = None) -> list[dict]:
    """Ordered [{date, price}] from a history dataset (one asset)."""
    rows = [r for r in ds.rows if r.get("price") is not None]
    assets = sorted({r["asset"] for r in rows if r.get("asset")})
    if asset:
        asset = asset.upper()
        rows = [r for r in rows if r.get("asset") in (asset, None)]
        if not rows:
            raise IngestError(f"no price rows for asset {asset} "
                              f"(assets present: {assets or 'none'})")
    elif len(assets) > 1:
        raise IngestError(f"price history has multiple assets {assets}; "
                          "pick one with --asset")
    series = []
    for r in rows:
        if r["price"] <= 0:
            raise IngestError("prices must be > 0")
        series.append({"date": r.get("date"), "price": r["price"]})
    if all(s["date"] for s in series):
        series.sort(key=lambda s: s["date"])
    return series


__all__ = ["Dataset", "IngestError", "SecretRefused", "load_dataset",
           "load_prices", "parse_assignments", "parse_date",
           "parse_number", "price_series"]
