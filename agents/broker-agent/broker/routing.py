"""Paper order-routing simulation on a supplied tick series.

No broker connection, no order is placed anywhere. Fills are a stated
model, not a prediction of real execution:
- market: fills from the first tick, slippage applied against you.
- limit buy fills when tick <= limit (sell: tick >= limit), at the
  tick price moved by slippage but never worse than the limit.
- stop buy triggers when tick >= stop (sell: tick <= stop), then
  fills like a market order from the triggering tick.
- partial fills: per-tick capacity is the tick's volume column when
  present, capped further by --max-fill-per-tick when given.
Multiple orders are each simulated independently against the same
ticks (no queue interaction between them).
"""
from __future__ import annotations

from .ingest import parse_number


def load_ticks(ds) -> list[dict]:
    ticks = []
    for i, row in enumerate(ds.rows):
        price = parse_number(row.get("price"))
        if price is None:
            bid, ask = parse_number(row.get("bid")), parse_number(row.get("ask"))
            if bid is not None and ask is not None:
                price = (bid + ask) / 2.0
        if price is None or price <= 0:
            continue
        ticks.append({"index": i, "timestamp": row.get("timestamp"),
                      "price": price,
                      "volume": parse_number(row.get("volume"))})
    if not ticks:
        raise ValueError("no usable ticks: need a price (or bid+ask) column "
                         "with positive values")
    return ticks


def _slipped(price, side, slippage_bps):
    f = slippage_bps / 10000.0
    return price * (1 + f) if side == "buy" else price * (1 - f)


def simulate_order(ticks, side, qty, order_type="market", limit_price=None,
                   stop_price=None, slippage_bps=0.0, max_fill_per_tick=None,
                   symbol=None) -> dict:
    side = str(side).lower().strip()
    order_type = str(order_type).lower().strip().replace("-", "_")
    if side not in ("buy", "sell"):
        raise ValueError(f"side must be buy or sell, got {side!r}")
    if order_type not in ("market", "limit", "stop", "stop_limit"):
        raise ValueError(f"order_type must be market|limit|stop|stop_limit, "
                         f"got {order_type!r}")
    if qty is None or qty <= 0:
        raise ValueError("quantity must be > 0")
    if order_type in ("limit", "stop_limit") and not limit_price:
        raise ValueError(f"{order_type} order needs a limit price")
    if order_type in ("stop", "stop_limit") and not stop_price:
        raise ValueError(f"{order_type} order needs a stop price")
    if slippage_bps < 0:
        raise ValueError("slippage_bps must be >= 0")

    arrival = ticks[0]["price"]
    remaining, fills, triggered = float(qty), [], order_type in ("market", "limit")
    trigger_tick = None
    for tick in ticks:
        if remaining <= 0:
            break
        p = tick["price"]
        if not triggered:
            hit = p >= stop_price if side == "buy" else p <= stop_price
            if not hit:
                continue
            triggered, trigger_tick = True, tick["index"]
            if order_type == "stop_limit":
                # falls through to limit logic from this tick on
                pass
        if order_type == "limit" or (order_type == "stop_limit" and triggered):
            eligible = p <= limit_price if side == "buy" else p >= limit_price
            if not eligible:
                continue
            raw = _slipped(p, side, slippage_bps)
            fill_price = min(limit_price, raw) if side == "buy" \
                else max(limit_price, raw)
        else:  # market, or triggered stop
            fill_price = _slipped(p, side, slippage_bps)
        capacity = remaining
        if tick["volume"] is not None:
            capacity = min(capacity, max(tick["volume"], 0.0))
        if max_fill_per_tick is not None:
            capacity = min(capacity, float(max_fill_per_tick))
        if capacity <= 0:
            continue
        fills.append({"tick_index": tick["index"],
                      "timestamp": tick["timestamp"],
                      "tick_price": p, "fill_price": round(fill_price, 6),
                      "qty": capacity})
        remaining -= capacity

    filled = float(qty) - remaining
    avg = (sum(f["fill_price"] * f["qty"] for f in fills) / filled
           if filled > 0 else None)
    # signed cost vs arrival: positive = worse than arrival
    slip_bps = None
    if avg is not None:
        slip_bps = round(((avg - arrival) if side == "buy"
                          else (arrival - avg)) / arrival * 10000.0, 4)
    status = ("filled" if remaining == 0 else
              "partial" if filled > 0 else "unfilled")
    return {
        "paper_only": True, "symbol": symbol, "side": side,
        "order_type": order_type, "qty_ordered": float(qty),
        "limit_price": limit_price, "stop_price": stop_price,
        "slippage_bps_model": slippage_bps,
        "arrival_price": arrival, "triggered": triggered,
        "trigger_tick_index": trigger_tick,
        "status": status, "filled_qty": filled, "unfilled_qty": remaining,
        "fill_rate_pct": round(filled / float(qty) * 100.0, 4),
        "avg_fill_price": round(avg, 6) if avg is not None else None,
        "slippage_vs_arrival_bps": slip_bps,
        "fills": fills,
        "model_note": "Paper simulation on supplied ticks with the stated "
                      "slippage model. Not a real fill, not a prediction.",
    }


def simulate_orders(ticks_ds, orders: list[dict], slippage_bps=0.0,
                    max_fill_per_tick=None) -> dict:
    ticks = load_ticks(ticks_ds)
    results = []
    for o in orders:
        results.append(simulate_order(
            ticks, side=o.get("side", "buy"),
            qty=parse_number(o.get("quantity")),
            order_type=o.get("order_type") or "market",
            limit_price=parse_number(o.get("limit_price")),
            stop_price=parse_number(o.get("stop_price")),
            slippage_bps=(parse_number(o.get("slippage_bps"))
                          if parse_number(o.get("slippage_bps")) is not None
                          else slippage_bps),
            max_fill_per_tick=max_fill_per_tick,
            symbol=o.get("symbol")))
    return {"paper_only": True, "coverage": ticks_ds.coverage(),
            "ticks_used": len(ticks),
            "first_tick": ticks[0], "last_tick": ticks[-1],
            "orders": results}
