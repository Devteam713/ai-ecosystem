"""Odds math: conversions, no-vig, arbitrage, +EV/Kelly, middles, promos.

Pure standard-library arithmetic over odds the user supplies. This module
places no bets, logs into no book, and scrapes nothing. Alerts only.
"""
from __future__ import annotations

import math
import re
from fractions import Fraction

SECRET_RE = re.compile(
    r"(sk_live_|sk_test_|ghp_|github_pat_|AKIA[0-9A-Z]{16}|xox[bap]-|"
    r"-----BEGIN [A-Z ]*PRIVATE KEY-----|api[_-]?key\s*[:=]\s*\S+|"
    r"password\s*[:=]\s*\S+|bearer\s+[A-Za-z0-9._-]{16,})", re.I)


class InputError(ValueError):
    """Bad user input; CLI maps this to exit 2 without a traceback."""


def reject_secret_shaped(text: str, where: str = "input") -> None:
    if text and SECRET_RE.search(text):
        raise InputError(
            f"secret-shaped value in {where} refused (not echoed); "
            "this agent takes odds only, never credentials")


# ---------------------------------------------------------------- conversions
def american_to_decimal(american: float) -> float:
    if american == 0 or -100 < american < 100:
        raise InputError(f"invalid American odds: {american} "
                         "(must be >= 100 or <= -100)")
    return 1.0 + (american / 100.0 if american > 0 else 100.0 / -american)


def decimal_to_american(decimal: float) -> float:
    if decimal <= 1.0:
        raise InputError(f"invalid decimal odds: {decimal} (must be > 1.0)")
    if decimal >= 2.0:
        return round((decimal - 1.0) * 100.0)
    return round(-100.0 / (decimal - 1.0))


def fractional_to_decimal(frac: str) -> float:
    try:
        f = Fraction(frac.strip())
    except (ValueError, ZeroDivisionError):
        raise InputError(f"invalid fractional odds: {frac!r} (use e.g. 5/2)")
    if f <= 0:
        raise InputError(f"invalid fractional odds: {frac!r} (must be > 0)")
    return 1.0 + float(f)


def decimal_to_fractional(decimal: float) -> str:
    if decimal <= 1.0:
        raise InputError(f"invalid decimal odds: {decimal} (must be > 1.0)")
    f = Fraction(decimal - 1.0).limit_denominator(100)
    return f"{f.numerator}/{f.denominator}"


def parse_odds(value, fmt: str = "auto") -> float:
    """Return decimal odds from American / decimal / fractional input.

    fmt: 'american' | 'decimal' | 'fractional' | 'auto'. Auto rules are
    explicit: 'a/b' string -> fractional; number with |x| >= 100 or
    x <= -100 -> American; 1 < x < 100 -> decimal. Ambiguous bare numbers
    like 2 are decimal by rule; pass fmt to override.
    """
    if fmt == "fractional" or (fmt == "auto" and isinstance(value, str)
                               and "/" in value):
        return fractional_to_decimal(str(value))
    try:
        x = float(value)
    except (TypeError, ValueError):
        raise InputError(f"unparseable odds: {value!r}")
    if fmt == "american":
        return american_to_decimal(x)
    if fmt == "decimal":
        if x <= 1.0:
            raise InputError(f"invalid decimal odds: {x} (must be > 1.0)")
        return x
    if fmt != "auto":
        raise InputError(f"unknown odds format: {fmt!r}")
    if x >= 100 or x <= -100:
        return american_to_decimal(x)
    if x > 1.0:
        return x
    raise InputError(f"unparseable odds: {value!r}")


def implied_probability(decimal: float) -> float:
    if decimal <= 1.0:
        raise InputError(f"invalid decimal odds: {decimal} (must be > 1.0)")
    return 1.0 / decimal


def convert(value, fmt: str = "auto") -> dict:
    dec = parse_odds(value, fmt)
    return {
        "input": value, "input_format": fmt,
        "decimal": round(dec, 6),
        "american": decimal_to_american(dec),
        "fractional": decimal_to_fractional(dec),
        "implied_probability": round(implied_probability(dec), 6),
    }


# ------------------------------------------------------------------- no-vig
def no_vig(decimal_odds: list[float]) -> dict:
    """Remove the overround proportionally (multiplicative method)."""
    if len(decimal_odds) < 2:
        raise InputError("no-vig needs at least 2 outcomes")
    raw = [implied_probability(d) for d in decimal_odds]
    book = sum(raw)
    fair = [p / book for p in raw]
    return {
        "method": "proportional (multiplicative)",
        "overround": round(book - 1.0, 6),
        "book_percentage": round(book * 100, 4),
        "raw_implied": [round(p, 6) for p in raw],
        "fair_probabilities": [round(p, 6) for p in fair],
        "fair_decimal_odds": [round(1.0 / p, 6) for p in fair],
        "fair_american_odds": [decimal_to_american(1.0 / p) for p in fair],
    }


# ---------------------------------------------------------------- arbitrage
def arbitrage(legs: list[dict], total_stake: float = 100.0,
              round_to: float | None = None) -> dict:
    """legs: [{book, outcome, decimal}]. Arb iff sum(1/odds) < 1.

    Stake sizing equalizes payout on every outcome. With round_to set,
    stakes snap to that increment and the residual (worst-case) outcome
    is shown honestly instead of pretending the lock survives rounding.
    """
    if len(legs) < 2:
        raise InputError("arbitrage needs at least 2 legs")
    if total_stake <= 0:
        raise InputError("total_stake must be > 0")
    for leg in legs:
        if leg["decimal"] <= 1.0:
            raise InputError(f"invalid decimal odds: {leg['decimal']}")
    inv_sum = sum(1.0 / leg["decimal"] for leg in legs)
    is_arb = inv_sum < 1.0
    payout = total_stake / inv_sum
    stakes = [total_stake * (1.0 / leg["decimal"]) / inv_sum for leg in legs]
    out_legs = []
    for leg, stake in zip(legs, stakes):
        out_legs.append({**leg, "stake": round(stake, 2),
                         "payout_if_wins": round(stake * leg["decimal"], 2)})
    result = {
        "is_arbitrage": is_arb,
        "inverse_odds_sum": round(inv_sum, 6),
        "total_stake": total_stake,
        "legs": out_legs,
        "guaranteed_payout": round(payout, 2) if is_arb else None,
        "guaranteed_profit": round(payout - total_stake, 2) if is_arb else None,
        "roi_percent": round((payout / total_stake - 1.0) * 100, 4)
                       if is_arb else round((1.0 / inv_sum - 1.0) * 100, 4),
        "note": ("equal-payout sizing; profit locked only if every leg is "
                 "accepted at these odds" if is_arb else
                 "no arbitrage: inverse-odds sum >= 1, best case still loses"),
    }
    if round_to:
        if round_to <= 0:
            raise InputError("round_to must be > 0")
        rounded = [max(round_to, round(s / round_to) * round_to)
                   for s in stakes]
        spent = sum(rounded)
        outcomes = [round(r * leg["decimal"] - spent, 2)
                    for r, leg in zip(rounded, legs)]
        result["rounded"] = {
            "round_to": round_to,
            "stakes": [round(r, 2) for r in rounded],
            "total_spent": round(spent, 2),
            "profit_by_outcome": outcomes,
            "worst_case_profit": min(outcomes),
            "best_case_profit": max(outcomes),
            "residual_risk": ("rounding breaks the perfect lock; worst case "
                              "is shown, not hidden"),
        }
    return result


def best_prices(markets: list[dict]) -> list[dict]:
    """markets: [{book, outcomes: {name: decimal}}] -> best price per outcome."""
    best: dict[str, dict] = {}
    for m in markets:
        for name, dec in m["outcomes"].items():
            if dec <= 1.0:
                raise InputError(f"invalid decimal odds: {dec}")
            if name not in best or dec > best[name]["decimal"]:
                best[name] = {"outcome": name, "book": m["book"],
                              "decimal": dec}
    return [best[k] for k in sorted(best)]


# --------------------------------------------------------------------- +EV
def expected_value(decimal: float, true_probability: float,
                   stake: float = 100.0) -> dict:
    if decimal <= 1.0:
        raise InputError(f"invalid decimal odds: {decimal}")
    if not 0.0 < true_probability < 1.0:
        raise InputError("true_probability must be between 0 and 1")
    ev_per_unit = true_probability * (decimal - 1.0) - (1.0 - true_probability)
    return {
        "decimal_odds": decimal,
        "true_probability": true_probability,
        "implied_probability": round(implied_probability(decimal), 6),
        "edge_percent": round((true_probability
                               - implied_probability(decimal)) * 100, 4),
        "ev_per_unit_staked": round(ev_per_unit, 6),
        "ev_on_stake": round(ev_per_unit * stake, 2),
        "stake": stake,
        "is_positive_ev": ev_per_unit > 0,
    }


def kelly(decimal: float, true_probability: float, bankroll: float,
          fraction: float = 0.25, cap_percent: float = 2.0) -> dict:
    """Full Kelly f* = (bp - q)/b, then fractional + hard cap. Never
    recommends a stake on a non-+EV price."""
    if bankroll <= 0:
        raise InputError("bankroll must be > 0")
    if not 0.0 < fraction <= 1.0:
        raise InputError("fraction must be in (0, 1]")
    if cap_percent <= 0:
        raise InputError("cap_percent must be > 0")
    ev = expected_value(decimal, true_probability)
    b = decimal - 1.0
    full = (b * true_probability - (1.0 - true_probability)) / b
    capped_fraction = min(max(full, 0.0) * fraction, cap_percent / 100.0)
    return {
        **ev,
        "full_kelly_fraction": round(full, 6),
        "fraction_applied": fraction,
        "cap_percent": cap_percent,
        "recommended_fraction_of_bankroll": round(capped_fraction, 6),
        "recommended_stake": round(bankroll * capped_fraction, 2),
        "bankroll": bankroll,
        "note": ("no stake: price is not +EV at the supplied probability"
                 if full <= 0 else
                 "fractional Kelly with hard cap; full Kelly is shown for "
                 "reference, not recommended"),
    }


def clv(bet_decimal: float, closing_decimal: float,
        closing_opposite_decimal: float | None = None) -> dict:
    """Closing line value vs the closing price (no-vig if both sides given)."""
    if closing_opposite_decimal:
        fair_close = no_vig([closing_decimal,
                             closing_opposite_decimal])["fair_decimal_odds"][0]
        basis = "no-vig closing"
    else:
        fair_close = closing_decimal
        basis = "raw closing (vig included; understates CLV)"
    return {
        "bet_decimal": bet_decimal,
        "closing_decimal": closing_decimal,
        "fair_closing_decimal": round(fair_close, 6),
        "basis": basis,
        "clv_percent": round((bet_decimal / fair_close - 1.0) * 100, 4),
        "beat_the_close": bet_decimal > fair_close,
    }


# ------------------------------------------------------------------- middles
def middle(leg_a: dict, leg_b: dict, hit_probability: float,
           total_stake: float = 100.0) -> dict:
    """Two opposing spread/total legs with a gap between the numbers.

    leg: {book, line, decimal}. Sized equal-payout like an arb; the
    middle hits with the user-supplied probability (both legs win),
    otherwise one leg wins and the other loses (pushes ignored, labeled).
    """
    if not 0.0 <= hit_probability <= 1.0:
        raise InputError("hit_probability must be between 0 and 1")
    for leg in (leg_a, leg_b):
        if leg["decimal"] <= 1.0:
            raise InputError(f"invalid decimal odds: {leg['decimal']}")
    gap = abs(float(leg_a["line"]) - float(leg_b["line"]))
    base = arbitrage([{"book": leg_a["book"], "outcome": "A",
                       "decimal": leg_a["decimal"]},
                      {"book": leg_b["book"], "outcome": "B",
                       "decimal": leg_b["decimal"]}], total_stake)
    stake_a, stake_b = (base["legs"][0]["stake"], base["legs"][1]["stake"])
    both_win = stake_a * leg_a["decimal"] + stake_b * leg_b["decimal"] \
        - total_stake
    one_wins = base["legs"][0]["payout_if_wins"] - total_stake
    ev = hit_probability * both_win + (1 - hit_probability) * one_wins
    breakeven = (-one_wins / (both_win - one_wins)
                 if both_win != one_wins else None)
    return {
        "legs": [leg_a, leg_b],
        "middle_gap_points": gap,
        "stakes": [stake_a, stake_b],
        "total_stake": total_stake,
        "profit_if_middle_hits": round(both_win, 2),
        "profit_if_one_leg_wins": round(one_wins, 2),
        "hit_probability_supplied": hit_probability,
        "expected_value": round(ev, 2),
        "breakeven_hit_probability": (round(breakeven, 6)
                                      if breakeven is not None else None),
        "note": ("pushes/refunds ignored; hit probability is user-supplied, "
                 "not estimated by this agent"),
    }


# --------------------------------------------------------------------- promos
def free_bet_conversion(free_bet_amount: float, free_bet_decimal: float,
                        hedge_decimal: float,
                        stake_returned: bool = False) -> dict:
    """Hedge a free/bonus bet. Standard case: stake NOT returned, only
    winnings paid. Hedge stake equalizes profit either way."""
    if free_bet_amount <= 0:
        raise InputError("free_bet_amount must be > 0")
    for d in (free_bet_decimal, hedge_decimal):
        if d <= 1.0:
            raise InputError(f"invalid decimal odds: {d}")
    winnings = free_bet_amount * (free_bet_decimal - 1.0 if not stake_returned
                                  else free_bet_decimal)
    # If free bet wins: profit = winnings - hedge_stake.
    # If hedge wins:   profit = hedge_stake*(hedge_decimal-1).
    # Equalize: hedge_stake = winnings / hedge_decimal.
    hedge_stake = winnings / hedge_decimal
    locked = hedge_stake * (hedge_decimal - 1.0)
    return {
        "free_bet_amount": free_bet_amount,
        "free_bet_decimal": free_bet_decimal,
        "hedge_decimal": hedge_decimal,
        "stake_returned": stake_returned,
        "hedge_stake": round(hedge_stake, 2),
        "locked_profit": round(locked, 2),
        "conversion_percent": round(locked / free_bet_amount * 100, 4),
        "note": ("conversion rises with longer free-bet odds; hedge must be "
                 "accepted at the quoted price"),
    }


def deposit_match(deposit: float, match_percent: float, cap: float,
                  rollover_multiple: float,
                  assumed_hold_percent: float = 4.5) -> dict:
    if deposit <= 0 or cap < 0 or rollover_multiple < 0:
        raise InputError("deposit > 0, cap >= 0, rollover >= 0 required")
    bonus = min(deposit * match_percent / 100.0, cap)
    wagering = (deposit + bonus) * rollover_multiple
    expected_cost = wagering * assumed_hold_percent / 100.0
    return {
        "deposit": deposit, "match_percent": match_percent, "cap": cap,
        "bonus": round(bonus, 2),
        "rollover_multiple": rollover_multiple,
        "wagering_requirement": round(wagering, 2),
        "assumed_hold_percent": assumed_hold_percent,
        "expected_cost_to_clear": round(expected_cost, 2),
        "expected_net_value": round(bonus - expected_cost, 2),
        "note": ("hold % is a labeled assumption; +EV hedging clears "
                 "rollover cheaper, -EV play makes it worse"),
    }
