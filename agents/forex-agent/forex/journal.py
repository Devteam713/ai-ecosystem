"""Paper trade journal: JSON file store, P&L incl. spread + swap costs.

PAPER ONLY -- records hypothetical trades at prices you supply; no
orders are placed anywhere. Net P&L (account currency) =
gross (pips moved x pip value x lots, sign by side)
- spread cost (spread_pips x pip value x lots)
+ swap total (signed swap pips/night x pip value x lots x nights,
  triple-Wednesday multiplier when wednesday_rollovers supplied).
Commission/slippage are not modeled unless you fold them into spread.
"""
from __future__ import annotations

import datetime
import json
from pathlib import Path

from .pairs import pip_size, pip_value, swap_cost, spread_cost


def _load(path) -> dict:
    p = Path(path)
    if not p.exists():
        return {"paper_only": True, "trades": []}
    data = json.loads(p.read_text())
    if not isinstance(data, dict) or "trades" not in data:
        raise ValueError(f"{path} is not a forex journal file")
    return data


def _save(path, data):
    Path(path).write_text(json.dumps(data, indent=2) + "\n")


def add_trade(path, pair, side, lots, entry_price, account_currency=None,
              conversion_rate=None, spread_pips=0.0, swap_pips_per_night=0.0,
              opened=None, notes="") -> dict:
    side = side.lower()
    if side not in ("long", "short"):
        raise ValueError("side must be long or short")
    if lots <= 0 or entry_price <= 0:
        raise ValueError("lots and entry_price must be positive")
    pv = pip_value(pair, lots, account_currency, entry_price, conversion_rate)
    data = _load(path)
    trade = {
        "id": (max((t["id"] for t in data["trades"]), default=0) + 1),
        "paper": True, "pair": pv["pair"], "side": side, "lots": lots,
        "entry_price": entry_price, "exit_price": None, "status": "open",
        "account_currency": pv["account_currency"],
        "conversion_rate_account_per_quote":
            pv["conversion_rate_account_per_quote"],
        "pip_size": pv["pip_size"],
        "pip_value": pv["pip_value"],
        "spread_pips": spread_pips,
        "swap_pips_per_night": swap_pips_per_night,
        "opened": opened or datetime.date.today().isoformat(),
        "closed": None, "notes": notes, "pnl": None,
    }
    data["trades"].append(trade)
    _save(path, data)
    return trade


def close_trade(path, trade_id, exit_price, nights=0, wednesday_rollovers=0,
                triple_wednesday=True, closed=None) -> dict:
    if exit_price <= 0:
        raise ValueError("exit_price must be positive")
    data = _load(path)
    for t in data["trades"]:
        if t["id"] == trade_id:
            break
    else:
        raise ValueError(f"no trade with id {trade_id}")
    if t["status"] != "open":
        raise ValueError(f"trade {trade_id} is already closed")
    move_pips = (exit_price - t["entry_price"]) / t["pip_size"]
    if t["side"] == "short":
        move_pips = -move_pips
    gross = move_pips * t["pip_value"]
    spread = spread_cost(t["pair"], t["lots"], t["spread_pips"],
                         t["account_currency"],
                         conversion_rate=t["conversion_rate_account_per_quote"]
                         )["spread_cost"]
    swap = swap_cost(
        t["pair"], t["lots"], t["side"],
        swap_long_pips=t["swap_pips_per_night"],
        swap_short_pips=t["swap_pips_per_night"], nights=nights,
        wednesday_rollovers=wednesday_rollovers,
        triple_wednesday=triple_wednesday,
        account_currency=t["account_currency"],
        conversion_rate=t["conversion_rate_account_per_quote"])["swap_total"]
    t.update({
        "exit_price": exit_price, "status": "closed",
        "closed": closed or datetime.date.today().isoformat(),
        "nights_held": nights,
        "pnl": {
            "pips_moved_in_favour": round(move_pips, 2),
            "gross": round(gross, 2),
            "spread_cost": spread,
            "swap_total": swap,
            "net": round(gross - spread + swap, 2),
            "account_currency": t["account_currency"],
        },
    })
    _save(path, data)
    return t


def list_trades(path, status=None) -> dict:
    data = _load(path)
    trades = [t for t in data["trades"]
              if status is None or t["status"] == status]
    return {"paper_only": True, "count": len(trades), "trades": trades}


def summary(path) -> dict:
    data = _load(path)
    closed = [t for t in data["trades"] if t["status"] == "closed"]
    open_ = [t for t in data["trades"] if t["status"] == "open"]
    by_ccy = {}
    for t in closed:
        c = t["account_currency"]
        agg = by_ccy.setdefault(c, {"closed": 0, "wins": 0, "net": 0.0,
                                    "gross": 0.0, "spread_cost": 0.0,
                                    "swap_total": 0.0})
        agg["closed"] += 1
        agg["wins"] += 1 if t["pnl"]["net"] > 0 else 0
        for k in ("net", "gross", "spread_cost", "swap_total"):
            agg[k] = round(agg[k] + t["pnl"][k], 2)
    for agg in by_ccy.values():
        agg["win_rate_pct"] = (round(agg["wins"] / agg["closed"] * 100, 2)
                               if agg["closed"] else None)
    return {"paper_only": True, "open_trades": len(open_),
            "closed_trades": len(closed), "by_account_currency": by_ccy,
            "note": "Paper results at supplied prices; past paper P&L "
                    "does not predict real trading results."}
