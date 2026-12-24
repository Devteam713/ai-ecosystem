"""Pip value, position sizing, margin, spread and swap math.

PAPER ONLY. Every price, rate and swap figure is supplied by the caller;
nothing here fetches a feed, places an order, or promises profit.

Conventions (stated, because brokers differ):
- Pair "EURUSD" / "EUR/USD": base=EUR, quote=USD, price = quote per base.
- Pip size 0.01 for JPY pairs, 0.0001 otherwise.
- Lot sizes in base-currency units: standard 100,000 / mini 10,000 /
  micro 1,000.
- conversion_rate = account-currency units per 1 quote-currency unit.
  If omitted it is derived only when that is exact: 1.0 when
  account == quote, 1/price when account == base (price required).
  Otherwise it must be supplied -- it is never guessed.
- Swap input is in pips per night per standard lot, signed
  (positive = credit to you, negative = debit), as supplied from your
  broker's table. Brokers quoting "points" (1 point = 0.1 pip on
  5-digit pricing): divide points by 10 to get pips.
"""
from __future__ import annotations

import datetime

LOT_UNITS = {"standard": 100_000, "mini": 10_000, "micro": 1_000}


def parse_pair(pair: str) -> tuple[str, str]:
    p = pair.strip().upper().replace("/", "").replace("-", "").replace("_", "")
    if len(p) != 6 or not p.isalpha():
        raise ValueError(f"pair must look like EURUSD or EUR/USD, got {pair!r}")
    return p[:3], p[3:]


def pip_size(pair: str) -> float:
    base, quote = parse_pair(pair)
    return 0.01 if "JPY" in (base, quote) else 0.0001


def _conversion(pair, account_currency, price, conversion_rate):
    base, quote = parse_pair(pair)
    acct = (account_currency or quote).upper()
    if conversion_rate is not None:
        if conversion_rate <= 0:
            raise ValueError("conversion_rate must be positive")
        return acct, float(conversion_rate), "supplied"
    if acct == quote:
        return acct, 1.0, "account==quote"
    if acct == base:
        if not price or price <= 0:
            raise ValueError("price required to derive conversion when "
                             "account currency is the base currency")
        return acct, 1.0 / price, "1/price (account==base)"
    raise ValueError(
        f"conversion_rate required: account {acct} is neither base {base} "
        f"nor quote {quote}; supply account-per-quote rate")


def pip_value(pair, lots=1.0, account_currency=None, price=None,
              conversion_rate=None) -> dict:
    """Value of one pip, in account currency, for `lots` standard lots."""
    if lots <= 0:
        raise ValueError("lots must be positive")
    base, quote = parse_pair(pair)
    acct, conv, how = _conversion(pair, account_currency, price,
                                  conversion_rate)
    ps = pip_size(pair)
    per_std_quote = LOT_UNITS["standard"] * ps
    per_std = per_std_quote * conv
    return {
        "pair": base + quote, "base": base, "quote": quote,
        "account_currency": acct, "pip_size": ps, "lots": lots,
        "units": lots * LOT_UNITS["standard"],
        "pip_value_per_standard_lot_quote": round(per_std_quote, 8),
        "conversion_rate_account_per_quote": conv,
        "conversion_source": how,
        "pip_value_per_standard_lot": round(per_std, 8),
        "pip_value": round(per_std * lots, 8),
        "pip_value_mini_lot": round(per_std / 10, 8),
        "pip_value_micro_lot": round(per_std / 100, 8),
    }


def position_size(pair, balance, risk_pct, stop_pips, account_currency=None,
                  price=None, conversion_rate=None) -> dict:
    """Lots such that stop_pips of adverse move loses risk_pct of balance."""
    if balance <= 0 or risk_pct <= 0 or stop_pips <= 0:
        raise ValueError("balance, risk_pct and stop_pips must be positive")
    if risk_pct > 100:
        raise ValueError("risk_pct cannot exceed 100")
    pv = pip_value(pair, 1.0, account_currency, price, conversion_rate)
    risk_amount = balance * risk_pct / 100.0
    lots_exact = risk_amount / (stop_pips * pv["pip_value_per_standard_lot"])
    # Round DOWN to whole micro lots (0.01 standard) so risk never exceeds
    # the stated budget due to rounding.
    micro = int(lots_exact * 100)
    lots_rounded = micro / 100.0
    return {
        **pv, "balance": balance, "risk_pct": risk_pct,
        "risk_amount": round(risk_amount, 2), "stop_pips": stop_pips,
        "lots_exact": round(lots_exact, 6),
        "lots_rounded_down_micro": lots_rounded,
        "mini_lots_rounded": round(lots_rounded * 10, 4),
        "micro_lots_rounded": micro,
        "units_rounded": int(lots_rounded * LOT_UNITS["standard"]),
        "actual_risk_at_stop_rounded": round(
            lots_rounded * stop_pips * pv["pip_value_per_standard_lot"], 2),
        "note": "Paper sizing math only; a real stop can slip/gap beyond "
                "stop_pips, so actual loss can exceed risk_amount.",
    }


def margin(pair, lots, price, leverage, account_currency=None,
           conversion_rate=None, equity=None, used_margin_other=0.0) -> dict:
    """Required margin = notional (account ccy) / leverage.

    Notional in quote = units * price; converted at conversion_rate
    (derived exactly when account is base or quote, else supplied).
    """
    if lots <= 0 or price <= 0 or leverage <= 0:
        raise ValueError("lots, price and leverage must be positive")
    base, quote = parse_pair(pair)
    acct, conv, how = _conversion(pair, account_currency, price,
                                  conversion_rate)
    units = lots * LOT_UNITS["standard"]
    notional_account = units * price * conv
    required = notional_account / leverage
    out = {
        "pair": base + quote, "lots": lots, "units": units, "price": price,
        "leverage": leverage, "account_currency": acct,
        "conversion_rate_account_per_quote": conv, "conversion_source": how,
        "notional_account_currency": round(notional_account, 2),
        "required_margin": round(required, 2),
        "note": "Broker margin rules vary (tiered leverage, weekend/news "
                "increases, margin-call/stop-out levels); verify yours.",
    }
    if equity is not None:
        used = required + used_margin_other
        out.update({
            "equity": equity,
            "used_margin_total": round(used, 2),
            "free_margin": round(equity - used, 2),
            "margin_level_pct": (round(equity / used * 100, 2)
                                 if used > 0 else None),
        })
    return out


def spread_cost(pair, lots, spread_pips, account_currency=None, price=None,
                conversion_rate=None) -> dict:
    """Round-trip spread cost model: spread_pips x pip value x lots.

    You pay the spread once per round trip in this model (buy at ask,
    sell at bid); slippage/commission are separate and not included.
    """
    if spread_pips < 0:
        raise ValueError("spread_pips cannot be negative")
    pv = pip_value(pair, lots, account_currency, price, conversion_rate)
    return {**pv, "spread_pips": spread_pips,
            "spread_cost": round(spread_pips * pv["pip_value"], 2),
            "note": "Excludes commission and slippage."}


def swap_cost(pair, lots, side, swap_long_pips=None, swap_short_pips=None,
              nights=1, wednesday_rollovers=0, triple_wednesday=True,
              account_currency=None, price=None, conversion_rate=None) -> dict:
    """Rollover cost/credit: swap pips/night x pip value x lots x nights.

    triple_wednesday: each Wednesday rollover counts 3x (weekend value
    dates), i.e. multiplier = nights + 2*wednesday_rollovers. Broker
    rollover day/time and triple day vary -- supplied figures rule.
    """
    side = side.lower()
    if side not in ("long", "short"):
        raise ValueError("side must be long or short")
    swap_pips = swap_long_pips if side == "long" else swap_short_pips
    if swap_pips is None:
        raise ValueError(f"swap_{side}_pips must be supplied (from your "
                         "broker's table; never guessed)")
    if nights < 0 or wednesday_rollovers < 0 or wednesday_rollovers > nights:
        raise ValueError("need 0 <= wednesday_rollovers <= nights")
    pv = pip_value(pair, lots, account_currency, price, conversion_rate)
    multiplier = nights + (2 * wednesday_rollovers if triple_wednesday else 0)
    total = swap_pips * pv["pip_value"] * multiplier
    return {**pv, "side": side, "swap_pips_per_night": swap_pips,
            "nights": nights, "wednesday_rollovers": wednesday_rollovers,
            "triple_wednesday": triple_wednesday,
            "night_multiplier": multiplier,
            "swap_total": round(total, 2),
            "swap_per_night": round(swap_pips * pv["pip_value"], 2),
            "note": "Positive = credit, negative = debit. Model only; "
                    "broker swap tables change and vary by account type."}


def swap_for_dates(pair, lots, side, open_date, close_date, **kw) -> dict:
    """swap_cost with nights/Wednesdays counted from ISO dates.

    Nights = (close - open).days; a Wednesday rollover is counted for
    each Wednesday date d with open_date <= d < close_date.
    """
    o = datetime.date.fromisoformat(open_date)
    c = datetime.date.fromisoformat(close_date)
    nights = (c - o).days
    if nights < 0:
        raise ValueError("close_date before open_date")
    weds = sum(1 for i in range(nights)
               if (o + datetime.timedelta(days=i)).weekday() == 2)
    out = swap_cost(pair, lots, side, nights=nights,
                    wednesday_rollovers=weds, **kw)
    out.update({"open_date": open_date, "close_date": close_date})
    return out
