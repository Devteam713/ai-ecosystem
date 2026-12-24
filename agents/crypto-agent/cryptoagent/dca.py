"""DCA planner + backtest on a user-supplied price history.

Fees and slippage are modeled explicitly. A backtest describes the
supplied history only - it is not a prediction and promises no profit.
Paper only; nothing is bought.
"""
from __future__ import annotations


def _check(amount, fee_pct, slippage_pct):
    if amount <= 0:
        raise ValueError("amount per period must be > 0")
    if not 0 <= fee_pct < 100:
        raise ValueError("fee_pct must be in [0, 100)")
    if slippage_pct < 0:
        raise ValueError("slippage_pct cannot be negative")


def plan_dca(amount: float, periods: int, interval: str = "monthly",
             fee_pct: float = 0.0, slippage_pct: float = 0.0,
             assumed_price: float | None = None) -> dict:
    """Forward plan: contributions, estimated fees, units at an assumed
    (user-supplied) price. Without a price, units are unavailable -
    future prices are never invented."""
    _check(amount, fee_pct, slippage_pct)
    if periods < 1:
        raise ValueError("periods must be >= 1")
    if assumed_price is not None and assumed_price <= 0:
        raise ValueError("assumed_price must be > 0")
    fee_each = amount * fee_pct / 100
    net_each = amount - fee_each
    if assumed_price:
        eff = assumed_price * (1 + slippage_pct / 100)
        units_each = net_each / eff
        units = {"per_period": round(units_each, 8),
                 "total": round(units_each * periods, 8),
                 "at_assumed_price": assumed_price,
                 "effective_price_with_slippage": round(eff, 8),
                 "note": "units only if every buy executed at the "
                         "assumed price - actual prices will differ"}
    else:
        units = {"value": None, "available": False,
                 "reason": "no assumed price supplied; future prices "
                           "are not predicted"}
    return {
        "mode": "PAPER ONLY - plan, nothing is bought",
        "amount_per_period": amount, "periods": periods,
        "interval": interval,
        "total_contributed": round(amount * periods, 2),
        "fee_pct": fee_pct, "slippage_pct": slippage_pct,
        "estimated_fees_total": round(fee_each * periods, 2),
        "net_invested_total": round(net_each * periods, 2),
        "units": units,
        "note": "DCA spreads entry timing; it does not guarantee a "
                "profit or protect against loss.",
    }


def backtest_dca(series: list[dict], amount: float, every: int = 1,
                 fee_pct: float = 0.0, slippage_pct: float = 0.0) -> dict:
    """Buy `amount` every `every` rows of the supplied series.
    series: [{date, price}] oldest first."""
    _check(amount, fee_pct, slippage_pct)
    if every < 1:
        raise ValueError("every must be >= 1")
    if len(series) < 2:
        return {"available": False,
                "reason": "backtest needs at least 2 supplied prices",
                "points": len(series)}
    buys = series[::every]
    units = fees = 0.0
    for point in buys:
        eff = point["price"] * (1 + slippage_pct / 100)
        fee = amount * fee_pct / 100
        fees += fee
        units += (amount - fee) / eff
    contributed = amount * len(buys)
    final_price = series[-1]["price"]
    final_value = units * final_price
    # Lump-sum comparison on the same supplied history, same costs.
    lump_units = (contributed * (1 - fee_pct / 100)
                  / (series[0]["price"] * (1 + slippage_pct / 100)))
    lump_value = lump_units * final_price
    return {
        "available": True,
        "mode": "PAPER ONLY - backtest on supplied history, "
                "not a prediction, no profit promised",
        "points": len(series), "buys": len(buys), "every": every,
        "amount_per_buy": amount,
        "fee_pct": fee_pct, "slippage_pct": slippage_pct,
        "total_contributed": round(contributed, 2),
        "total_fees": round(fees, 2),
        "units_accumulated": round(units, 8),
        "average_cost_per_unit": round(contributed / units, 8),
        "first_price": series[0]["price"], "final_price": final_price,
        "final_value": round(final_value, 2),
        "pnl": round(final_value - contributed, 2),
        "return_pct": round((final_value / contributed - 1) * 100, 4),
        "lump_sum_comparison": {
            "units": round(lump_units, 8),
            "final_value": round(lump_value, 2),
            "pnl": round(lump_value - contributed, 2),
            "note": "same total, bought once at the first supplied "
                    "price with the same fee/slippage assumptions",
        },
    }
