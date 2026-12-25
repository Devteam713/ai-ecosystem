"""Paper trading engine. Paper first -- this module never signs or sends.

Live gate (all required, none bypassable here): Erik's own wallet,
explicit approval per trade, and >= 50 closed paper trades. This code
contains no signing path at all; build_unsigned_tx() returns a plain
description for Erik to review/sign in his own wallet, and refuses
until the paper gate is met.
"""
from __future__ import annotations

import datetime

from .amm import InputError, quote as amm_quote
from .risk import assess

LIVE_GATE_CLOSED_PAPER_TRADES = 50

DEFAULT_CONFIG = {
    "starting_balance_usd": 1000.0,
    "per_trade_cap_percent": 5.0,      # of equity, per entry
    "daily_loss_limit_percent": 5.0,   # of starting balance -> lockout
    "gas_estimate_usd": 0.50,          # per paper fill, labeled estimate
    "stop_loss_percent": 20.0,
    "take_profit_percent": 40.0,
    "trailing_stop_percent": 35.0,
}


def _now():
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def new_state(config: dict | None = None) -> dict:
    cfg = {**DEFAULT_CONFIG, **(config or {})}
    return {"config": cfg, "cash_usd": cfg["starting_balance_usd"],
            "positions": {}, "closed": [], "day": _now()[:10],
            "day_start_equity_usd": cfg["starting_balance_usd"],
            "locked_out": False, "paper_only": True}


def equity(state: dict, prices: dict | None = None) -> float:
    total = state["cash_usd"]
    for sym, pos in state["positions"].items():
        price = (prices or {}).get(sym, pos["entry_price_usd"])
        total += pos["qty"] * float(price)
    return total


def _check_day(state, prices):
    today = _now()[:10]
    if state.get("day") != today:
        state["day"] = today
        state["day_start_equity_usd"] = equity(state, prices)
        state["locked_out"] = False
    limit = state["config"]["daily_loss_limit_percent"] / 100
    if equity(state, prices) <= state["day_start_equity_usd"] * (1 - limit):
        state["locked_out"] = True
    return state["locked_out"]


def paper_buy(state: dict, token: dict, pool: dict, amount_usd: float,
              price_usd: float) -> dict:
    """Buy `amount_usd` of token at supplied price/pool. Risk gate first."""
    if amount_usd <= 0 or price_usd <= 0:
        raise InputError("amount_usd and price_usd must be > 0")
    if _check_day(state, {token.get("symbol", "?"): price_usd}):
        return {"filled": False, "reason": "daily loss lockout active",
                "paper_only": True}
    q = None
    if pool and pool.get("reserve_in") and pool.get("reserve_out"):
        # Pool quoted in USD-in / token-out terms as supplied.
        q = amm_quote(pool["reserve_in"], pool["reserve_out"], amount_usd,
                      fee=pool.get("fee", 0.003),
                      slippage_tolerance=pool.get("slippage_tolerance", 0.005))
    verdict = assess(token, q)
    if verdict["verdict"] != "pass":
        return {"filled": False, "reason": "risk gate refused",
                "risk": verdict, "paper_only": True}
    eq = equity(state)
    cap = eq * state["config"]["per_trade_cap_percent"] / 100
    if amount_usd > cap:
        return {"filled": False,
                "reason": f"per-trade cap: ${amount_usd:.2f} > "
                          f"{state['config']['per_trade_cap_percent']:.0f}% "
                          f"of equity (${cap:.2f})",
                "paper_only": True}
    gas = state["config"]["gas_estimate_usd"]
    if amount_usd + gas > state["cash_usd"]:
        return {"filled": False, "reason": "insufficient paper cash",
                "paper_only": True}
    qty = q["amount_out"] if q else amount_usd / price_usd
    eff_price = amount_usd / qty if qty else price_usd
    sym = token.get("symbol", "TOKEN")
    state["cash_usd"] -= amount_usd + gas
    pos = state["positions"].get(sym)
    if pos:
        total_qty = pos["qty"] + qty
        pos["entry_price_usd"] = (
            pos["entry_price_usd"] * pos["qty"] + eff_price * qty) / total_qty
        pos["qty"] = total_qty
        pos["cost_usd"] += amount_usd + gas
        pos["peak_price_usd"] = max(pos["peak_price_usd"], eff_price)
    else:
        state["positions"][sym] = {
            "symbol": sym, "qty": qty, "entry_price_usd": eff_price,
            "peak_price_usd": eff_price, "cost_usd": amount_usd + gas,
            "opened_at": _now()}
    return {"filled": True, "paper_only": True, "symbol": sym, "qty": qty,
            "effective_price_usd": eff_price, "amount_usd": amount_usd,
            "gas_estimate_usd": gas, "quote": q, "risk": verdict,
            "cash_usd": state["cash_usd"]}


def paper_sell(state: dict, symbol: str, price_usd: float,
               fraction: float = 1.0, reason: str = "manual") -> dict:
    if price_usd <= 0 or not 0 < fraction <= 1:
        raise InputError("price_usd > 0 and 0 < fraction <= 1 required")
    pos = state["positions"].get(symbol)
    if not pos:
        return {"filled": False, "reason": f"no paper position in {symbol}",
                "paper_only": True}
    qty = pos["qty"] * fraction
    gas = state["config"]["gas_estimate_usd"]
    proceeds = qty * price_usd - gas
    cost = pos["cost_usd"] * fraction
    pnl = proceeds - cost
    state["cash_usd"] += proceeds
    pos["qty"] -= qty
    pos["cost_usd"] -= cost
    closed = {"symbol": symbol, "qty": qty, "entry_price_usd":
              pos["entry_price_usd"], "exit_price_usd": price_usd,
              "pnl_usd": pnl, "reason": reason, "closed_at": _now(),
              "paper_only": True}
    state["closed"].append(closed)
    if pos["qty"] <= 1e-12:
        del state["positions"][symbol]
    _check_day(state, {})
    return {"filled": True, "paper_only": True, **closed,
            "cash_usd": state["cash_usd"], "locked_out": state["locked_out"]}


def check_exits(state: dict, prices: dict) -> list[dict]:
    """Stop / take-profit / trailing exits at supplied prices."""
    cfg, actions = state["config"], []
    for sym, pos in list(state["positions"].items()):
        price = prices.get(sym)
        if price is None:
            actions.append({"symbol": sym, "action": "unavailable",
                            "reason": "no price supplied, never invented"})
            continue
        price = float(price)
        pos["peak_price_usd"] = max(pos["peak_price_usd"], price)
        change = (price / pos["entry_price_usd"] - 1) * 100
        drawdown = (1 - price / pos["peak_price_usd"]) * 100
        reason = None
        if change <= -cfg["stop_loss_percent"]:
            reason = "stop_loss"
        elif change >= cfg["take_profit_percent"]:
            reason = "take_profit"
        elif drawdown >= cfg["trailing_stop_percent"] and change > 0:
            reason = "trailing_stop"
        if reason:
            actions.append(paper_sell(state, sym, price, reason=reason))
        else:
            actions.append({"symbol": sym, "action": "hold",
                            "change_percent": change,
                            "drawdown_from_peak_percent": drawdown})
    return actions


def report(state: dict, prices: dict | None = None) -> dict:
    closed = state["closed"]
    realized = sum(c["pnl_usd"] for c in closed)
    wins = sum(1 for c in closed if c["pnl_usd"] > 0)
    return {
        "paper_only": True, "cash_usd": state["cash_usd"],
        "equity_usd": equity(state, prices),
        "open_positions": state["positions"],
        "closed_trades": len(closed), "wins": wins,
        "losses": len(closed) - wins, "realized_pnl_usd": realized,
        "locked_out": state["locked_out"],
        "live_gate": live_gate(state),
    }


def live_gate(state: dict) -> dict:
    n = len(state["closed"])
    return {
        "closed_paper_trades": n,
        "required_closed_paper_trades": LIVE_GATE_CLOSED_PAPER_TRADES,
        "paper_gate_met": n >= LIVE_GATE_CLOSED_PAPER_TRADES,
        "live_trading": "disabled in this agent -- never signs or sends",
        "remaining_gates": [
            "Erik's own wallet (seed/keys never enter this agent)",
            "explicit approval per trade",
            f"{LIVE_GATE_CLOSED_PAPER_TRADES} closed paper trades "
            f"({n} so far)"],
    }


def build_unsigned_tx(state: dict, description: dict) -> dict:
    """Unsigned intent description only. Refuses until paper gate met.

    Contains no signing material and cannot broadcast anything; Erik
    reviews and signs in his own wallet if he ever enables live.
    """
    gate = live_gate(state)
    if not gate["paper_gate_met"]:
        return {"built": False, "reason": "paper gate not met",
                "live_gate": gate, "signed": False, "sent": False}
    return {"built": True, "signed": False, "sent": False,
            "unsigned_intent": description,
            "note": "Review and sign in your own wallet; this agent "
                    "never holds keys and never broadcasts."}
