"""DCA vs lump-sum on a user-supplied price history. Paper only: no orders,
no broker. Dividends, taxes and slippage are NOT modeled (stated in output);
an optional per-trade fee is an explicit input, default 0."""
from __future__ import annotations


def _r(x, nd=2):
    return round(x, nd) if x is not None else None


def dca_vs_lump(series, amount, every=1, fee_per_trade=0.0):
    """series: [(date, price)] sorted. Lump buys at the first price; DCA
    splits `amount` evenly across every `every`-th price point (including
    the first). Both valued at the last price."""
    if amount <= 0:
        raise ValueError("amount must be > 0")
    if every < 1:
        raise ValueError("every must be >= 1")
    if fee_per_trade < 0:
        raise ValueError("fee_per_trade must be >= 0")
    if len(series) < 2:
        raise ValueError("need at least 2 price points")
    buy_points = series[::every]
    if len(buy_points) < 1:
        raise ValueError("no DCA buy points")
    per = amount / len(buy_points)
    if per <= fee_per_trade:
        raise ValueError("per-trade DCA amount must exceed fee_per_trade")
    if amount <= fee_per_trade:
        raise ValueError("amount must exceed fee_per_trade")
    last_date, last_price = series[-1]

    lump_shares = (amount - fee_per_trade) / series[0][1]
    lump_value = lump_shares * last_price

    dca_shares = sum((per - fee_per_trade) / p for _, p in buy_points)
    dca_value = dca_shares * last_price

    def block(shares, value, trades):
        return {"shares": _r(shares, 6), "end_value": _r(value),
                "gain": _r(value - amount),
                "return_pct": _r((value - amount) / amount * 100, 4),
                "avg_cost_per_share": _r(amount / shares, 4) if shares else None,
                "trades": trades,
                "fees_paid": _r(fee_per_trade * trades)}

    return {
        "paper_only": True,
        "amount": amount, "fee_per_trade": fee_per_trade,
        "price_points": len(series),
        "start": {"date": str(series[0][0]), "price": series[0][1]},
        "end": {"date": str(last_date), "price": last_price},
        "dca_every_n_points": every,
        "dca_amount_per_buy": _r(per, 4),
        "lump_sum": block(lump_shares, lump_value, 1),
        "dca": block(dca_shares, dca_value, len(buy_points)),
        "difference_dca_minus_lump_end_value": _r(dca_value - lump_value),
        "not_modeled": ["dividends", "taxes", "slippage", "bid/ask spread"],
        "note": "Historical arithmetic on the prices you supplied. Past "
                "performance does not predict future results; neither "
                "strategy is promised to win.",
    }
