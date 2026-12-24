"""CLI: python3 -m optionstrader <command> ...

JSON on stdout. Exit codes: 0 ok (unavailable results are reported
in-band, not errors), 2 usage/input error with a clean `error: ...`.
PAPER / EDUCATION ONLY: no command places an order or connects to a
broker or exchange; there are no keys to configure.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .positions import PositionsError, evaluate_positions, load_positions
from .pricing import greeks, implied_volatility
from .risk import risk_report
from .strategies import build_strategy, iron_condor, payoff_summary, \
    payoff_table, single

EXAMPLES = Path(__file__).resolve().parent.parent / "examples"
PAPER = "PAPER / EDUCATION ONLY - no live orders, no broker/exchange " \
        "connection, no keys; nothing here promises profit"


def _floats(csv: str) -> list[float]:
    try:
        return [float(x) for x in csv.split(",") if x.strip()]
    except ValueError:
        raise ValueError(f"expected comma-separated numbers, got {csv!r}")


def _strategy_args(sp):
    sp.add_argument("--strategy", required=True,
                    choices=["single", "vertical", "straddle", "strangle",
                             "iron_condor"])
    sp.add_argument("--strikes", required=True,
                    help="comma-separated, builder leg order (see README)")
    sp.add_argument("--premiums", required=True,
                    help="comma-separated per-share premiums, leg order")
    sp.add_argument("--kind", default="call", choices=["call", "put"],
                    help="for single/vertical")
    sp.add_argument("--side", default="long", choices=["long", "short"],
                    help="for single/straddle/strangle")
    sp.add_argument("--quantity", type=int, default=1)
    return sp


def _legs(args):
    return build_strategy(args.strategy, _floats(args.strikes),
                          _floats(args.premiums), kind=args.kind,
                          side=args.side, quantity=args.quantity)


def _demo() -> dict:
    """Labeled synthetic walk-through; every number is sample math."""
    spot, rate, vol, years = 100.0, 0.03, 0.20, 30 / 365
    call = greeks("call", spot, 100.0, years, rate, vol)
    put = greeks("put", spot, 100.0, years, rate, vol)
    iv = implied_volatility("call", call["price"], spot, 100.0, years,
                            rate)
    condor = iron_condor(90, 95, 105, 110, 0.50, 1.50, 1.50, 0.50)
    naked = single("call", "short", 110, 1.50)
    book = load_positions(EXAMPLES / "synthetic_positions.json")
    return {
        "demo": True,
        "data_label": "SYNTHETIC SAMPLE DATA - invented underlying "
                      "'SYNTH' at 100, not a market quote or real trade",
        "paper_only": PAPER,
        "inputs": {"spot": spot, "rate": rate, "volatility": vol,
                   "years_to_expiry": round(years, 6)},
        "atm_call_100": call,
        "atm_put_100": put,
        "iv_round_trip_from_call_price": iv,
        "iron_condor_90_95_105_110": {
            "summary": payoff_summary(condor),
            "payoff_table": payoff_table(condor, 85, 115, 13),
            "risk": risk_report(condor, account_size=10000),
        },
        "naked_short_call_110_risk": risk_report(naked),
        "paper_positions": evaluate_positions(
            book, spot=spot, volatility=vol, rate=rate),
    }


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(
        prog="optionstrader",
        description="Options pricing/payoff/paper-position math. "
                    + PAPER + ".")
    sub = p.add_subparsers(dest="cmd", required=True)

    def market(sp, vol=True):
        sp.add_argument("--kind", required=True, choices=["call", "put"])
        sp.add_argument("--spot", type=float, required=True)
        sp.add_argument("--strike", type=float, required=True)
        sp.add_argument("--years", type=float, required=True,
                        help="years to expiry, e.g. 0.0822 for 30 days")
        sp.add_argument("--rate", type=float, default=0.0)
        if vol:
            sp.add_argument("--volatility", type=float, default=0.20)
        sp.add_argument("--dividend-yield", type=float, default=0.0)
        return sp

    market(sub.add_parser("price", help="Black-Scholes price + Greeks"))
    sp = market(sub.add_parser("iv", help="implied volatility solver"),
                vol=False)
    sp.add_argument("--market-price", type=float, required=True)
    sp = _strategy_args(sub.add_parser(
        "strategy", help="expiry payoff summary + table + risk"))
    sp.add_argument("--low", type=float, default=None)
    sp.add_argument("--high", type=float, default=None)
    sp.add_argument("--steps", type=int, default=21)
    sp.add_argument("--account-size", type=float, default=None)
    _strategy_args(sub.add_parser("risk", help="risk checks only")) \
        .add_argument("--account-size", type=float, default=None)
    sp = sub.add_parser("positions",
                        help="evaluate a paper-positions JSON file")
    sp.add_argument("file")
    sp.add_argument("--spot", type=float, default=None,
                    help="spot for every underlying (or use --spots)")
    sp.add_argument("--spots", default=None,
                    help="per-underlying spots, e.g. SYNTH=100,XYZ=42")
    sp.add_argument("--volatility", type=float, default=None)
    sp.add_argument("--rate", type=float, default=0.0)
    sp.add_argument("--years", type=float, default=None,
                    help="override years_to_expiry for mark-to-model")
    sub.add_parser("demo", help="run on the labeled synthetic sample")

    args = p.parse_args(argv)
    try:
        if args.cmd == "demo":
            out = _demo()
        elif args.cmd == "price":
            out = greeks(args.kind, args.spot, args.strike, args.years,
                         args.rate, args.volatility, args.dividend_yield)
        elif args.cmd == "iv":
            out = implied_volatility(args.kind, args.market_price,
                                     args.spot, args.strike, args.years,
                                     args.rate, args.dividend_yield)
        elif args.cmd == "strategy":
            legs = _legs(args)
            out = {"strategy": args.strategy, "paper_only": PAPER,
                   "summary": payoff_summary(legs),
                   "payoff_table": payoff_table(legs, args.low, args.high,
                                                args.steps),
                   "risk": risk_report(legs, args.account_size)}
        elif args.cmd == "risk":
            out = {"strategy": args.strategy, "paper_only": PAPER,
                   **risk_report(_legs(args), args.account_size)}
        elif args.cmd == "positions":
            spots = {}
            if args.spots:
                for pair in args.spots.split(","):
                    name, _, value = pair.partition("=")
                    if not name.strip() or not value.strip():
                        raise ValueError("--spots expects NAME=price pairs")
                    spots[name.strip()] = float(value)
            out = evaluate_positions(load_positions(args.file),
                                     spot=args.spot, spots=spots,
                                     volatility=args.volatility,
                                     rate=args.rate,
                                     years_to_expiry=args.years)
        else:  # pragma: no cover - argparse restricts choices
            p.error(f"unknown command {args.cmd}")
        print(json.dumps(out, indent=2, default=str))
        return 0
    except (PositionsError, ValueError, OSError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
