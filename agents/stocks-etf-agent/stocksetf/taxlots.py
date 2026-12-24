"""Tax-lot FIFO realized-gain ESTIMATE from supplied buy/sell transactions.

This is arithmetic on your records, labeled an estimate everywhere: it is
not tax advice and does not model wash sales, corporate actions, fees,
specific identification, or any jurisdiction's rules. Holding-period split
uses >365 days = long-term as a stated convention only."""
from __future__ import annotations

from collections import deque


def _r(x, nd=2):
    return round(x, nd) if x is not None else None


def fifo_realized(ds):
    lots = {}  # ticker -> deque of [date, shares_remaining, cost_per_share]
    sales, total_gain = [], 0.0
    short_gain = long_gain = 0.0
    for r in ds.rows:  # sorted by date at ingest
        t = r["ticker"]
        if r["action"] == "buy":
            lots.setdefault(t, deque()).append(
                [r["date"], r["shares"], r["price_per_share"]])
            continue
        # sell
        remaining = r["shares"]
        available = sum(lot[1] for lot in lots.get(t, ()))
        if remaining > available + 1e-9:
            raise ValueError(
                f"sell of {remaining} {t} on {r['date']} exceeds bought "
                f"lots on record ({available}); supply the missing buys "
                "instead of estimating basis")
        consumed = []
        while remaining > 1e-9:
            lot = lots[t][0]
            take = min(lot[1], remaining)
            basis = take * lot[2]
            proceeds = take * r["price_per_share"]
            gain = proceeds - basis
            days = (r["date"] - lot[0]).days
            term = "long" if days > 365 else "short"
            consumed.append({
                "acquired": str(lot[0]), "shares": _r(take, 6),
                "cost_per_share": lot[2], "basis": _r(basis),
                "proceeds": _r(proceeds), "gain": _r(gain),
                "holding_days": days, "term_convention": term})
            total_gain += gain
            if term == "long":
                long_gain += gain
            else:
                short_gain += gain
            lot[1] -= take
            remaining -= take
            if lot[1] <= 1e-9:
                lots[t].popleft()
        sales.append({
            "ticker": t, "sold": str(r["date"]), "shares": r["shares"],
            "sale_price_per_share": r["price_per_share"],
            "proceeds": _r(r["shares"] * r["price_per_share"]),
            "realized_gain_estimate": _r(sum(c["gain"] for c in consumed)),
            "lots_consumed_fifo": consumed})
    open_lots = [{"ticker": t, "acquired": str(d), "shares": _r(s, 6),
                  "cost_per_share": c, "basis": _r(s * c)}
                 for t, q in sorted(lots.items()) for d, s, c in q if s > 1e-9]
    return {
        "estimate": True,
        "label": "ESTIMATE - not tax advice",
        "method": "FIFO lot consumption; long-term convention = held "
                  ">365 days",
        "not_modeled": ["wash sales", "corporate actions/splits",
                        "fees/commissions", "specific identification",
                        "jurisdiction-specific rules", "tax rates/amount owed"],
        "sales": sales,
        "total_realized_gain_estimate": _r(total_gain),
        "short_term_gain_estimate": _r(short_gain),
        "long_term_gain_estimate": _r(long_gain),
        "open_lots_remaining": open_lots}
