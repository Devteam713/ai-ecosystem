"""Rebalancing plan to target weights: a paper trade list with
estimated fees. Nothing is executed; there is no wallet/exchange access.
"""
from __future__ import annotations


def _normalize_targets(targets: dict[str, float]) -> dict[str, float]:
    if not targets:
        raise ValueError("no target weights given")
    if any(v < 0 for v in targets.values()):
        raise ValueError("target weights cannot be negative")
    total = sum(targets.values())
    if abs(total - 1.0) <= 0.001:
        return {a: v * 100 for a, v in targets.items()}
    if abs(total - 100.0) <= 0.1:
        return dict(targets)
    raise ValueError(f"target weights must sum to 100% (or 1.0); "
                     f"they sum to {total:g}")


def rebalance(values: dict[str, float], targets: dict[str, float],
              prices: dict[str, float] | None = None,
              fee_pct: float = 0.0, min_trade_usd: float = 0.0) -> dict:
    """values: current USD value per asset (from supplied prices).
    targets: percent or fraction weights. Assets held but absent from
    targets get target 0 (stated, not hidden)."""
    prices = prices or {}
    if not 0 <= fee_pct < 100:
        raise ValueError("fee_pct must be in [0, 100)")
    if min_trade_usd < 0:
        raise ValueError("min_trade_usd cannot be negative")
    targets = _normalize_targets(
        {a.upper(): v for a, v in targets.items()})
    values = {a.upper(): v for a, v in values.items()}
    if any(v < 0 for v in values.values()):
        raise ValueError("current values cannot be negative")
    total = sum(values.values())
    if total <= 0:
        raise ValueError("total current value must be > 0 - supply "
                         "prices for held assets first")
    trades, skipped = [], []
    for asset in sorted(set(values) | set(targets)):
        current = values.get(asset, 0.0)
        target_pct = targets.get(asset, 0.0)
        target_value = total * target_pct / 100
        delta = target_value - current
        price = prices.get(asset)
        row = {
            "asset": asset,
            "current_value": round(current, 2),
            "current_pct": round(current / total * 100, 4),
            "target_pct": round(target_pct, 4),
            "target_value": round(target_value, 2),
            "delta_usd": round(delta, 2),
            "action": ("buy" if delta > 0.005 else
                       "sell" if delta < -0.005 else "hold"),
            "delta_quantity": (round(delta / price, 8) if price else
                               {"value": None, "available": False,
                                "reason": f"no user-supplied price "
                                          f"for {asset}"}),
            "estimated_fee": round(abs(delta) * fee_pct / 100, 2),
        }
        if asset not in targets:
            row["note"] = "not in targets: target assumed 0%"
        if 0 < abs(delta) < min_trade_usd:
            row["skipped"] = f"below min_trade_usd {min_trade_usd}"
            skipped.append(row)
        else:
            trades.append(row)
    return {
        "mode": "PAPER ONLY - trade list for review, nothing executed",
        "total_value": round(total, 2),
        "fee_pct": fee_pct, "min_trade_usd": min_trade_usd,
        "trades": trades,
        "skipped_below_minimum": skipped,
        "delta_usd_sum": round(sum(t["delta_usd"] for t in trades)
                               + sum(s["delta_usd"] for s in skipped), 2),
        "estimated_fees_total": round(
            sum(t["estimated_fee"] for t in trades), 2),
        "note": "Deltas sum to ~0 before fees (fees/minimums leave a "
                "small residual). Selling may have tax consequences - "
                "this is not tax or financial advice.",
    }
