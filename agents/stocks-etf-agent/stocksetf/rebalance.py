"""Rebalancing plan to target weights: a PAPER trade list only. Nothing is
ordered; share counts use prices from your holdings file. A target ticker
you don't hold (no supplied price) gets a dollar amount and unavailable
shares - no price is invented."""
from __future__ import annotations

import csv
import io
import json
from pathlib import Path

from .ingest import IngestError, parse_number


def _r(x, nd=2):
    return round(x, nd) if x is not None else None


def parse_targets(text=None, path=None):
    """'CORE=50,BOND=20' or a CSV (ticker,target_pct) / JSON {ticker: pct}."""
    targets = {}
    if path:
        p = Path(path)
        if not p.exists():
            raise IngestError(f"targets file not found: {path}")
        raw = p.read_text(encoding="utf-8-sig")
        if p.suffix.lower() == ".json":
            data = json.loads(raw)
            if not isinstance(data, dict):
                raise IngestError("targets JSON must be {ticker: pct}")
            targets = {str(k).upper(): parse_number(v)
                       for k, v in data.items()}
        else:
            lines = [ln for ln in raw.splitlines()
                     if not ln.lstrip().startswith("#")]
            for row in csv.DictReader(io.StringIO("\n".join(lines))):
                cols = {k.strip().lower(): v for k, v in row.items() if k}
                ticker = cols.get("ticker") or cols.get("symbol")
                pct = None
                for k in ("target_pct", "target_weight_pct", "target",
                          "weight_pct", "pct"):
                    if k in cols:
                        pct = parse_number(cols[k])
                        break
                if not ticker or pct is None:
                    raise IngestError(f"bad targets row: {row}")
                targets[str(ticker).strip().upper()] = pct
    elif text:
        for part in str(text).split(","):
            if "=" not in part:
                raise IngestError(f"bad target {part!r}, want TICKER=pct")
            t, v = part.split("=", 1)
            pct = parse_number(v)
            if pct is None:
                raise IngestError(f"bad target pct in {part!r}")
            targets[t.strip().upper()] = pct
    else:
        raise IngestError("supply --targets TICKER=pct,... or --targets-file")
    if not targets or any(v is None or v < 0 for v in targets.values()):
        raise IngestError("targets must be non-negative percentages")
    total = sum(targets.values())
    if abs(total - 100.0) > 0.01:
        raise IngestError(f"target weights sum to {total:.4f}%, must sum "
                          "to 100% (include a CASH target if intended)")
    return targets


def rebalance_plan(ds, targets, tolerance_pct=0.5):
    """tolerance_pct: skip paper trades whose |delta| is under this % of
    total portfolio value (marked hold)."""
    if tolerance_pct < 0:
        raise ValueError("tolerance_pct must be >= 0")
    held = {}
    for r in ds.rows:  # aggregate duplicate tickers, value-weighted price
        h = held.setdefault(r["ticker"], {"shares": 0.0, "value": 0.0})
        h["shares"] += r["shares"]
        h["value"] += r["shares"] * r["price"]
    total = sum(h["value"] for h in held.values())
    if total <= 0:
        raise ValueError("portfolio total value is zero")
    tickers = sorted(set(held) | set(targets))
    trades = []
    for t in tickers:
        cur_value = held.get(t, {}).get("value", 0.0)
        cur_shares = held.get(t, {}).get("shares", 0.0)
        price = cur_value / cur_shares if cur_shares else None
        target_pct = targets.get(t, 0.0)
        target_value = total * target_pct / 100.0
        delta = target_value - cur_value
        if abs(delta) <= total * tolerance_pct / 100.0:
            action = "hold"
        elif delta > 0:
            action = "buy (paper)"
        else:
            action = "sell (paper)"
        trades.append({
            "ticker": t,
            "current_value": _r(cur_value),
            "current_weight_pct": _r(cur_value / total * 100, 4),
            "target_weight_pct": target_pct,
            "target_value": _r(target_value),
            "delta_dollars": _r(delta),
            "price_used": _r(price, 4) if price else None,
            "delta_shares": _r(delta / price, 6) if price else None,
            "delta_shares_unavailable_reason":
                None if price else
                "ticker not in holdings file; no supplied price, so share "
                "count is unavailable (dollar amount only)",
            "paper_action": action})
    return {
        "paper_only": True, "total_value": _r(total),
        "tolerance_pct_of_portfolio": tolerance_pct,
        "targets": targets, "trades": trades,
        "note": "Paper plan only - no orders are placed and no broker is "
                "connected. Prices are from your file; taxes/fees on any "
                "real trades are not modeled. Holdings absent from targets "
                "are targeted to 0%."}
