"""Ingest user-supplied CSV/JSON. No broker connections, no network.

A leading ``# SYNTHETIC`` comment line (CSV) or a filename containing
``synthetic`` labels the dataset as sample data in every output.
Missing values stay missing (None) -- never invented downstream.
"""
from __future__ import annotations

import csv
import io
import json
import re
from pathlib import Path


class IngestError(ValueError):
    pass


def _norm_header(h: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", str(h).strip().lower()).strip("_")


# canonical -> aliases (normalized), in priority order
ALIASES = {
    "broker": ["broker", "broker_name", "name", "firm", "provider"],
    "commission_per_trade": ["commission_per_trade", "commission", "trade_commission",
                             "commission_usd", "per_trade_fee"],
    "commission_per_share": ["commission_per_share", "per_share_commission"],
    "spread_bps": ["spread_bps", "avg_spread_bps", "spread", "average_spread_bps"],
    "account_fee_monthly": ["account_fee_monthly", "monthly_fee", "account_fee",
                            "monthly_account_fee"],
    "margin_rate_pct": ["margin_rate_pct", "margin_rate", "margin_interest_pct",
                        "margin_interest_rate"],
    "platform_score": ["platform_score", "platform_rating", "platform"],
    "features_count": ["features_count", "feature_count", "num_features", "features"],
    "timestamp": ["timestamp", "time", "datetime", "date", "ts"],
    "price": ["price", "last", "last_price", "close", "mid"],
    "bid": ["bid", "bid_price"],
    "ask": ["ask", "ask_price"],
    "volume": ["volume", "size", "qty_available", "liquidity"],
    "side": ["side", "direction", "buy_sell"],
    "order_type": ["order_type", "type"],
    "quantity": ["quantity", "qty", "shares", "ordered_qty", "qty_ordered"],
    "filled_qty": ["filled_qty", "qty_filled", "filled_quantity", "filled"],
    "limit_price": ["limit_price", "limit"],
    "stop_price": ["stop_price", "stop", "trigger_price"],
    "arrival_price": ["arrival_price", "arrival", "benchmark_price"],
    "fill_price": ["fill_price", "avg_fill_price", "average_fill_price", "executed_price"],
    "latency_ms": ["latency_ms", "latency", "fill_latency_ms"],
    "expected_fee": ["expected_fee", "expected", "fee_expected", "scheduled_fee"],
    "charged_fee": ["charged_fee", "charged", "fee_charged", "actual_fee", "fee"],
    "fee_per_unit": ["fee_per_unit", "rate_per_unit", "per_unit_fee"],
    "description": ["description", "desc", "item", "memo"],
    "symbol": ["symbol", "ticker", "instrument"],
}
_REVERSE = {a: c for c, aliases in ALIASES.items() for a in aliases}


def parse_number(v):
    """'$1,200.50' -> 1200.5 ; '(50)' -> -50.0 ; ''/None/'n/a' -> None."""
    if v is None or isinstance(v, bool):
        return None
    if isinstance(v, (int, float)):
        return float(v)
    s = str(v).strip()
    if not s or s.lower() in {"n/a", "na", "none", "null", "-", "unavailable"}:
        return None
    neg = s.startswith("(") and s.endswith(")")
    s = s.strip("()").replace("$", "").replace(",", "").replace("%", "").strip()
    try:
        x = float(s)
    except ValueError:
        return None
    return -x if neg else x


class Dataset:
    def __init__(self, rows, columns, synthetic, source):
        self.rows = rows                # list[dict] canonical keys, raw values
        self.columns = columns          # original headers
        self.synthetic = synthetic
        self.source = source

    @property
    def row_count(self):
        return len(self.rows)

    def coverage(self):
        present = sorted({k for r in self.rows for k, v in r.items()
                          if v is not None and str(v).strip() != ""})
        return {"source": self.source, "rows": self.row_count,
                "synthetic_sample": self.synthetic,
                "fields_present": present, "original_columns": self.columns}


def _canonical_rows(raw_rows, columns):
    mapping = {}
    for col in columns:
        canon = _REVERSE.get(_norm_header(col))
        if canon and canon not in mapping.values():
            mapping[col] = canon
    rows = []
    for raw in raw_rows:
        row = {}
        for col, val in raw.items():
            key = mapping.get(col, _norm_header(col))
            if key not in row:
                row[key] = val
        rows.append(row)
    return rows


def load_dataset(path) -> Dataset:
    p = Path(path)
    if not p.exists():
        raise IngestError(f"file not found: {path}")
    text = p.read_text(encoding="utf-8-sig")
    synthetic = "synthetic" in p.name.lower()
    if p.suffix.lower() == ".json":
        try:
            data = json.loads(text)
        except json.JSONDecodeError as e:
            raise IngestError(f"invalid JSON in {path}: {e}") from e
        if isinstance(data, dict):
            for key in ("records", "data", "rows", "brokers", "fills", "orders", "ticks"):
                if isinstance(data.get(key), list):
                    if data.get("synthetic") or data.get("synthetic_sample"):
                        synthetic = True
                    data = data[key]
                    break
            else:
                data = [data]
        if not isinstance(data, list) or not all(isinstance(r, dict) for r in data):
            raise IngestError("JSON must be a list of objects or {records|data|rows: [...]}")
        columns = []
        for r in data:
            for k in r:
                if k not in columns:
                    columns.append(k)
        return Dataset(_canonical_rows(data, columns), columns, synthetic, str(path))
    # CSV: strip comment lines, note SYNTHETIC label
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
        dialect = csv.Sniffer().sniff("\n".join(lines[:5]), delimiters=",;\t|")
    except csv.Error:
        dialect = csv.excel
    reader = csv.DictReader(io.StringIO("\n".join(lines)), dialect=dialect)
    if not reader.fieldnames:
        raise IngestError(f"no header row in {path}")
    raw = [r for r in reader if any(v is not None and str(v).strip() for v in r.values())]
    return Dataset(_canonical_rows(raw, list(reader.fieldnames)),
                   list(reader.fieldnames), synthetic, str(path))
