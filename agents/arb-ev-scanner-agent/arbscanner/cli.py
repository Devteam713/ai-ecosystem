"""CLI: python3 -m arbscanner <command> [options]
JSON on stdout. Exit 0 ok, 2 usage/input error. Alerts only; no bets
placed, no book logins, no scraping credentials."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .odds import (InputError, arbitrage, clv, convert, deposit_match,
                   expected_value, free_bet_conversion, kelly, middle,
                   no_vig, parse_odds, reject_secret_shaped)
from .scanner import LEGAL_NOTE, load_snapshot, scan

EXAMPLES = Path(__file__).resolve().parent.parent / "examples"


def _legs(spec: str, fmt: str) -> list[dict]:
    """'BookOne:Home:+105,BookTwo:Away:-102' -> legs (odds may contain /)."""
    reject_secret_shaped(spec, "legs")
    legs = []
    for part in spec.split(","):
        bits = part.strip().split(":")
        if len(bits) != 3:
            raise InputError(f"leg must be Book:Outcome:Odds, got {part!r}")
        book, outcome, odds = bits
        legs.append({"book": book, "outcome": outcome,
                     "decimal": parse_odds(odds, fmt)})
    return legs


def main(argv=None):
    p = argparse.ArgumentParser(
        prog="arbscanner",
        description="Arb/+EV/middle/promo scanner over supplied odds. "
                    "Alerts only; never places bets.")
    sub = p.add_subparsers(dest="cmd", required=True)

    sp = sub.add_parser("convert", help="convert odds between formats")
    sp.add_argument("odds")
    sp.add_argument("--format", default="auto",
                    choices=["auto", "american", "decimal", "fractional"])

    sp = sub.add_parser("novig", help="no-vig fair odds for a market")
    sp.add_argument("odds", nargs="+", help="one price per outcome")
    sp.add_argument("--format", default="american",
                    choices=["auto", "american", "decimal", "fractional"])

    sp = sub.add_parser("arb", help="arbitrage check + stake sizing")
    sp.add_argument("--legs", required=True,
                    help="Book:Outcome:Odds,Book:Outcome:Odds")
    sp.add_argument("--format", default="american",
                    choices=["auto", "american", "decimal", "fractional"])
    sp.add_argument("--stake", type=float, default=100.0)
    sp.add_argument("--round-to", type=float, default=None)

    sp = sub.add_parser("ev", help="+EV and Kelly sizing vs true probability")
    sp.add_argument("--odds", required=True)
    sp.add_argument("--format", default="american",
                    choices=["auto", "american", "decimal", "fractional"])
    sp.add_argument("--true-prob", type=float, required=True)
    sp.add_argument("--stake", type=float, default=100.0)
    sp.add_argument("--bankroll", type=float, default=None)
    sp.add_argument("--kelly-fraction", type=float, default=0.25)
    sp.add_argument("--kelly-cap-percent", type=float, default=2.0)

    sp = sub.add_parser("clv", help="closing line value")
    sp.add_argument("--bet", required=True)
    sp.add_argument("--close", required=True)
    sp.add_argument("--close-opposite", default=None)
    sp.add_argument("--format", default="american",
                    choices=["auto", "american", "decimal", "fractional"])

    sp = sub.add_parser("middle", help="middle EV from supplied hit rate")
    sp.add_argument("--leg-a", required=True, help="Book:Line:Odds")
    sp.add_argument("--leg-b", required=True, help="Book:Line:Odds")
    sp.add_argument("--format", default="american",
                    choices=["auto", "american", "decimal", "fractional"])
    sp.add_argument("--hit-prob", type=float, required=True)
    sp.add_argument("--stake", type=float, default=100.0)

    sp = sub.add_parser("promo", help="free-bet conversion / deposit match")
    sp.add_argument("--free-bet", type=float, default=None)
    sp.add_argument("--free-bet-odds", default=None)
    sp.add_argument("--hedge-odds", default=None)
    sp.add_argument("--stake-returned", action="store_true")
    sp.add_argument("--deposit", type=float, default=None)
    sp.add_argument("--match-percent", type=float, default=100.0)
    sp.add_argument("--cap", type=float, default=0.0)
    sp.add_argument("--rollover", type=float, default=0.0)
    sp.add_argument("--hold-percent", type=float, default=4.5)
    sp.add_argument("--format", default="american",
                    choices=["auto", "american", "decimal", "fractional"])

    sp = sub.add_parser("scan", help="scan a supplied odds snapshot JSON")
    sp.add_argument("file")
    sp.add_argument("--stake", type=float, default=100.0)
    sp.add_argument("--min-arb-roi", type=float, default=0.0)
    sp.add_argument("--min-ev", type=float, default=0.0)
    sp.add_argument("--bankroll", type=float, default=None)
    sp.add_argument("--round-to", type=float, default=None)
    sp.add_argument("--ttl-minutes", type=float, default=15.0)

    sub.add_parser("demo", help="run on labeled synthetic snapshot")
    args = p.parse_args(argv)
    try:
        if args.cmd == "convert":
            reject_secret_shaped(str(args.odds), "odds")
            out = convert(args.odds, args.format)
        elif args.cmd == "novig":
            out = no_vig([parse_odds(o, args.format) for o in args.odds])
        elif args.cmd == "arb":
            out = arbitrage(_legs(args.legs, args.format), args.stake,
                            round_to=args.round_to)
        elif args.cmd == "ev":
            dec = parse_odds(args.odds, args.format)
            out = (kelly(dec, args.true_prob, args.bankroll,
                         args.kelly_fraction, args.kelly_cap_percent)
                   if args.bankroll else
                   expected_value(dec, args.true_prob, args.stake))
        elif args.cmd == "clv":
            out = clv(parse_odds(args.bet, args.format),
                      parse_odds(args.close, args.format),
                      parse_odds(args.close_opposite, args.format)
                      if args.close_opposite else None)
        elif args.cmd == "middle":
            def leg(spec):
                bits = spec.split(":")
                if len(bits) != 3:
                    raise InputError(f"leg must be Book:Line:Odds, got {spec!r}")
                return {"book": bits[0], "line": float(bits[1]),
                        "decimal": parse_odds(bits[2], args.format)}
            out = middle(leg(args.leg_a), leg(args.leg_b), args.hit_prob,
                         args.stake)
        elif args.cmd == "promo":
            out = {}
            if args.free_bet is not None:
                if not args.free_bet_odds or not args.hedge_odds:
                    raise InputError("--free-bet needs --free-bet-odds and "
                                     "--hedge-odds")
                out["free_bet_conversion"] = free_bet_conversion(
                    args.free_bet,
                    parse_odds(args.free_bet_odds, args.format),
                    parse_odds(args.hedge_odds, args.format),
                    args.stake_returned)
            if args.deposit is not None:
                out["deposit_match"] = deposit_match(
                    args.deposit, args.match_percent, args.cap,
                    args.rollover, args.hold_percent)
            if not out:
                raise InputError("promo needs --free-bet or --deposit")
        elif args.cmd == "scan":
            out = scan(load_snapshot(args.file), total_stake=args.stake,
                       min_arb_roi_percent=args.min_arb_roi,
                       min_ev_percent=args.min_ev, bankroll=args.bankroll,
                       round_to=args.round_to,
                       alert_ttl_minutes=args.ttl_minutes)
        elif args.cmd == "demo":
            out = scan(load_snapshot(EXAMPLES / "synthetic_snapshot.json"),
                       bankroll=1000.0, round_to=1.0)
            out = {"demo": True, **out}
        out.setdefault("legal_note", LEGAL_NOTE)
        print(json.dumps(out, indent=2, default=str))
        return 0
    except InputError as e:
        print(f"error: {e}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
