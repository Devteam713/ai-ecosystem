"""LangChain tools (plain functions if langchain_core absent)."""
from __future__ import annotations

import json

from .odds import arbitrage, free_bet_conversion, kelly, parse_odds
from .scanner import load_snapshot, scan

SYSTEM_PROMPT = """You are the arb/EV scanner agent. You do odds math over
prices the user supplies and produce alerts only.
- NEVER place a bet, log into a sportsbook, scrape with credentials, or
  help circumvent a book's terms, limits, or local law.
- Cite the snapshot time and expiry; odds move and an alert is not a
  guarantee a price is still available.
- Arbitrage profit is locked only if every leg is accepted at the quoted
  odds; rounding residual risk must be shown, not hidden.
- +EV/Kelly use the supplied true probability or sharp no-vig reference;
  never invent a probability. Fractional Kelly with caps only.
- Missing reference or outcomes make that check unavailable, never faked.
- Warn that books may limit/close arb and +EV accounts, and that the user
  must check local law. No profit promises.
- Synthetic/example data must be called synthetic whenever quoted."""


def scan_supplied_odds(path: str, bankroll: float = 0.0) -> str:
    """Scan a supplied odds snapshot JSON for arbitrage and +EV alerts
    (alerts only; no bets placed)."""
    return json.dumps(scan(load_snapshot(path),
                           bankroll=bankroll or None), default=str)


def arbitrage_stakes(legs_json: str, total_stake: float = 100.0) -> str:
    """Arbitrage check + equal-payout stakes. legs_json: JSON list of
    {book, outcome, american} or {book, outcome, decimal}."""
    legs = []
    for leg in json.loads(legs_json):
        dec = leg.get("decimal") or parse_odds(leg["american"], "american")
        legs.append({"book": leg["book"], "outcome": leg["outcome"],
                     "decimal": float(dec)})
    return json.dumps(arbitrage(legs, total_stake), default=str)


def kelly_stake(american_odds: float, true_probability: float,
                bankroll: float) -> str:
    """+EV check and capped fractional-Kelly stake vs supplied probability."""
    return json.dumps(kelly(parse_odds(american_odds, "american"),
                            true_probability, bankroll), default=str)


def promo_conversion(free_bet_amount: float, free_bet_american: float,
                     hedge_american: float) -> str:
    """Free-bet hedge sizing and conversion percent (stake not returned)."""
    return json.dumps(free_bet_conversion(
        free_bet_amount, parse_odds(free_bet_american, "american"),
        parse_odds(hedge_american, "american")), default=str)


try:
    from langchain_core.tools import tool
    scan_supplied_odds = tool(scan_supplied_odds)
    arbitrage_stakes = tool(arbitrage_stakes)
    kelly_stake = tool(kelly_stake)
    promo_conversion = tool(promo_conversion)
except ImportError:
    pass

TOOLS = [scan_supplied_odds, arbitrage_stakes, kelly_stake, promo_conversion]
