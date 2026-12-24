"""Portfolio tracker: holdings, allocation, FIFO + average cost basis,
realized/unrealized P&L. Prices are user-supplied only; an asset without
a supplied price makes market value / allocation / unrealized P&L
unavailable (reported, never invented). Paper only.
"""
from __future__ import annotations

from collections import deque

from .ingest import Dataset, IngestError

_BUY = {"buy", "purchase", "bought", "long"}
_SELL = {"sell", "sale", "sold", "short_cover"}
_EPS = 1e-12


def _r(x, nd=2):
    return None if x is None else round(x, nd)


def _unavailable(reason):
    return {"value": None, "available": False, "reason": reason}


def _from_transactions(ds: Dataset) -> dict:
    for needed in ("asset", "side", "quantity", "price"):
        if needed not in ds.mapping:
            raise IngestError(
                f"transactions file is missing a '{needed}' column "
                f"(columns found: {ds.columns}); holdings files need "
                "asset + quantity (+ avg_cost or cost_basis)")
    rows = list(ds.rows)
    dated = all(r.get("date") for r in rows)
    if dated:
        rows.sort(key=lambda r: r["date"])  # stable: file order breaks ties
    fee_assumed_zero = "fee" not in ds.mapping

    lots: dict[str, deque] = {}        # FIFO: [qty, unit_cost_incl_fee]
    avg: dict[str, list] = {}          # asset -> [qty, avg_unit_cost]
    realized_fifo: dict[str, float] = {}
    realized_avg: dict[str, float] = {}
    fees_paid: dict[str, float] = {}
    trades: dict[str, int] = {}

    for i, r in enumerate(rows, 1):
        asset, side = r.get("asset"), r.get("side")
        qty, price = r.get("quantity"), r.get("price")
        fee = r.get("fee") or 0.0
        if not asset or qty is None or price is None or side is None:
            raise IngestError(f"row {i}: asset, side, quantity and price "
                              "are all required")
        if qty <= 0 or price <= 0 or fee < 0:
            raise IngestError(f"row {i}: quantity and price must be > 0, "
                              "fee >= 0")
        trades[asset] = trades.get(asset, 0) + 1
        fees_paid[asset] = fees_paid.get(asset, 0.0) + fee
        lots.setdefault(asset, deque())
        avg.setdefault(asset, [0.0, 0.0])
        realized_fifo.setdefault(asset, 0.0)
        realized_avg.setdefault(asset, 0.0)
        if side in _BUY:
            unit = (qty * price + fee) / qty
            lots[asset].append([qty, unit])
            held, avg_cost = avg[asset]
            avg[asset] = [held + qty,
                          (held * avg_cost + qty * price + fee)
                          / (held + qty)]
        elif side in _SELL:
            held = sum(lot[0] for lot in lots[asset])
            if qty > held + _EPS:
                raise IngestError(
                    f"row {i}: sell of {qty} {asset} exceeds holdings "
                    f"{held:g} - shorts/margin are not modeled; check "
                    "for missing buy/transfer rows")
            proceeds = qty * price - fee
            remaining, fifo_cost = qty, 0.0
            while remaining > _EPS:
                lot = lots[asset][0]
                take = min(lot[0], remaining)
                fifo_cost += take * lot[1]
                lot[0] -= take
                remaining -= take
                if lot[0] <= _EPS:
                    lots[asset].popleft()
            realized_fifo[asset] += proceeds - fifo_cost
            held_avg, avg_cost = avg[asset]
            realized_avg[asset] += proceeds - qty * avg_cost
            left = held_avg - qty
            avg[asset] = [left, avg_cost if left > _EPS else 0.0]
        else:
            raise IngestError(
                f"row {i}: unsupported side {side!r} - only buy/sell are "
                "modeled; record transfers/deposits/rewards as a buy at "
                "their cost basis if you want them tracked")

    assets = {}
    for asset in sorted(trades):
        qty = sum(lot[0] for lot in lots[asset])
        fifo_basis = sum(lot[0] * lot[1] for lot in lots[asset])
        avg_qty, avg_cost = avg[asset]
        assets[asset] = {
            "quantity": round(qty, 8),
            "trades": trades[asset],
            "fees_paid": _r(fees_paid[asset]),
            "fifo": {
                "cost_basis_remaining": _r(fifo_basis),
                "unit_cost": _r(fifo_basis / qty, 8) if qty > _EPS else None,
                "realized_pnl": _r(realized_fifo[asset]),
            },
            "average": {
                "cost_basis_remaining": _r(avg_qty * avg_cost),
                "unit_cost": _r(avg_cost, 8) if qty > _EPS else None,
                "realized_pnl": _r(realized_avg[asset]),
            },
        }
    return {"kind": "transactions", "assets": assets,
            "dated": dated, "fee_assumed_zero": fee_assumed_zero}


def _from_holdings(ds: Dataset) -> dict:
    assets = {}
    for i, r in enumerate(ds.rows, 1):
        asset, qty = r.get("asset"), r.get("quantity")
        if not asset or qty is None or qty < 0:
            raise IngestError(f"row {i}: holdings need asset and "
                              "quantity >= 0")
        basis = r.get("cost_basis")
        if basis is None and r.get("avg_cost") is not None:
            basis = qty * r["avg_cost"]
        entry = assets.setdefault(asset, {"quantity": 0.0, "basis": 0.0,
                                          "basis_known": True})
        entry["quantity"] += qty
        if basis is None:
            entry["basis_known"] = False
        else:
            entry["basis"] += basis
    out = {}
    for asset, e in sorted(assets.items()):
        qty = e["quantity"]
        if e["basis_known"]:
            avg = {"cost_basis_remaining": _r(e["basis"]),
                   "unit_cost": _r(e["basis"] / qty, 8) if qty else None,
                   "realized_pnl": _unavailable(
                       "holdings snapshot has no sell history")}
        else:
            avg = {"cost_basis_remaining": _unavailable(
                       "no avg_cost/cost_basis supplied for this asset"),
                   "unit_cost": None,
                   "realized_pnl": _unavailable(
                       "holdings snapshot has no sell history")}
        out[asset] = {
            "quantity": round(qty, 8),
            "fifo": {"cost_basis_remaining": _unavailable(
                         "FIFO needs dated buy lots (transactions file)"),
                     "unit_cost": None,
                     "realized_pnl": _unavailable(
                         "holdings snapshot has no sell history")},
            "average": avg,
        }
    return {"kind": "holdings_snapshot", "assets": out,
            "dated": False, "fee_assumed_zero": False}


def portfolio(ds: Dataset, prices: dict[str, float] | None = None) -> dict:
    """Holdings + cost basis + (when prices supplied) value/allocation."""
    prices = prices or {}
    base = (_from_transactions(ds) if "side" in ds.mapping
            else _from_holdings(ds))
    assets = base["assets"]
    held = {a: e for a, e in assets.items() if e["quantity"] > _EPS}
    missing_price = sorted(a for a in held if a not in prices)
    priced_total = 0.0
    for asset, e in assets.items():
        price = prices.get(asset)
        e["supplied_price"] = price
        if price is None or e["quantity"] <= _EPS:
            e["market_value"] = (_unavailable(
                f"no user-supplied price for {asset}; no live feed is used")
                if e["quantity"] > _EPS else 0.0)
            e["allocation_pct"] = _unavailable(
                "allocation needs a supplied price for every held asset")
            for method in ("fifo", "average"):
                e[method]["unrealized_pnl"] = _unavailable(
                    f"no user-supplied price for {asset}")
        else:
            value = e["quantity"] * price
            priced_total += value
            e["market_value"] = _r(value)
            for method in ("fifo", "average"):
                basis = e[method]["cost_basis_remaining"]
                e[method]["unrealized_pnl"] = (
                    _r(value - basis) if isinstance(basis, (int, float))
                    else _unavailable(
                        f"{method} cost basis unavailable for {asset}"))
    if held and not missing_price and priced_total > 0:
        for e in assets.values():
            if isinstance(e["market_value"], (int, float)):
                e["allocation_pct"] = round(
                    e["market_value"] / priced_total * 100, 4)
        total_value = _r(priced_total)
    elif not held:
        total_value = 0.0
    else:
        total_value = _unavailable(
            f"missing user-supplied prices for {missing_price}; "
            f"priced subtotal is {priced_total:.2f}")

    def total(method, key):
        vals = [e[method][key] for e in assets.values()]
        if all(isinstance(v, (int, float)) for v in vals):
            return _r(sum(vals))
        return _unavailable(f"{method} {key} unavailable for at least "
                            "one asset (see per-asset detail)")

    notes = ["PAPER ONLY: computed from your files; nothing was bought, "
             "sold, or connected to a wallet/exchange.",
             "Prices are user-supplied only - no live feed is claimed; "
             "stale prices give stale values."]
    if base["fee_assumed_zero"]:
        notes.append("No fee column: fees assumed 0, so P&L is gross of "
                     "fees.")
    if base["kind"] == "transactions" and not base["dated"]:
        notes.append("No complete date column: FIFO order is file order.")
    return {
        "coverage": ds.coverage(),
        "input_kind": base["kind"],
        "assets": assets,
        "totals": {
            "market_value": total_value,
            "priced_subtotal": _r(priced_total),
            "missing_prices": missing_price,
            "realized_pnl_fifo": total("fifo", "realized_pnl"),
            "realized_pnl_average": total("average", "realized_pnl"),
            "unrealized_pnl_fifo": total("fifo", "unrealized_pnl"),
            "unrealized_pnl_average": total("average", "unrealized_pnl"),
        },
        "notes": notes,
    }
