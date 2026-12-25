"""CLI: python3 -m dextrader <command> [options]
JSON on stdout. Exit 0 ok, 2 usage/input error. Paper first: never
signs, never sends, never takes a seed or private key."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .amm import (InputError, amount_in_for_out, compare_routes, quote,
                  reject_secret_shaped, route_quote)
from .paper import (build_unsigned_tx, check_exits, live_gate, new_state,
                    paper_buy, paper_sell, report)
from .risk import assess

EXAMPLES = Path(__file__).resolve().parent.parent / "examples"
NOTE = ("Paper only: no signing, no sending, no seed/private-key handling "
        "ever. Live would require Erik's own wallet, explicit approval "
        "per trade, and 50 closed paper trades. Not financial advice; "
        "DEX tokens can go to zero and honeypots cannot be sold.")


def _load_json(path):
    reject_secret_shaped(path, "path")
    try:
        text = Path(path).read_text()
    except OSError as exc:
        raise InputError(f"cannot read {path}: {exc.strerror or exc}")
    if not text.strip():
        raise InputError(f"{path} is empty")
    reject_secret_shaped(text, path)
    try:
        return json.loads(text)
    except json.JSONDecodeError as exc:
        raise InputError(f"{path} is not valid JSON: {exc.msg}")


def _state(path):
    if path and Path(path).exists():
        return _load_json(path)
    return new_state()


def _save(path, state):
    if path:
        Path(path).write_text(json.dumps(state, indent=2))


def main(argv=None):
    p = argparse.ArgumentParser(
        prog="dextrader",
        description="DEX AMM quotes + paper trading. Paper first; "
                    "never signs or sends.")
    sub = p.add_subparsers(dest="cmd", required=True)

    sp = sub.add_parser("quote", help="constant-product exact-in quote")
    sp.add_argument("--reserve-in", type=float, required=True)
    sp.add_argument("--reserve-out", type=float, required=True)
    sp.add_argument("--amount-in", type=float, required=True)
    sp.add_argument("--fee", type=float, default=0.003)
    sp.add_argument("--slippage", type=float, default=0.005)

    sp = sub.add_parser("exact-out", help="input needed for exact output")
    sp.add_argument("--reserve-in", type=float, required=True)
    sp.add_argument("--reserve-out", type=float, required=True)
    sp.add_argument("--amount-out", type=float, required=True)
    sp.add_argument("--fee", type=float, default=0.003)

    sp = sub.add_parser("route", help="compare supplied routes (JSON file)")
    sp.add_argument("file")
    sp.add_argument("--amount-in", type=float, required=True)
    sp.add_argument("--slippage", type=float, default=0.005)

    sp = sub.add_parser("risk", help="risk gate over supplied token JSON")
    sp.add_argument("file")

    sp = sub.add_parser("demo", help="labeled synthetic paper demo")
    sp.add_argument("--state", default=None)

    sp = sub.add_parser("buy", help="paper buy from supplied token/pool JSON")
    sp.add_argument("file")
    sp.add_argument("--amount-usd", type=float, required=True)
    sp.add_argument("--state", required=True)

    sp = sub.add_parser("sell", help="paper sell at supplied price")
    sp.add_argument("--symbol", required=True)
    sp.add_argument("--price-usd", type=float, required=True)
    sp.add_argument("--fraction", type=float, default=1.0)
    sp.add_argument("--state", required=True)

    sp = sub.add_parser("exits", help="stop/TP/trailing check, prices JSON")
    sp.add_argument("file", help='{"SYM": price_usd, ...}')
    sp.add_argument("--state", required=True)

    sp = sub.add_parser("report", help="paper portfolio report")
    sp.add_argument("--state", required=True)
    sp.add_argument("--prices", default=None)

    sp = sub.add_parser("gate", help="live-trading gate status")
    sp.add_argument("--state", default=None)

    sp = sub.add_parser("dexscreener",
                        help="parse supplied payload, or --live fetch")
    sp.add_argument("--file", default=None)
    sp.add_argument("--live", action="store_true",
                    help="explicit opt-in public fetch (off by default)")
    sp.add_argument("--chain", default=None)
    sp.add_argument("--pair", default=None)

    args = p.parse_args(argv)
    try:
        if args.cmd == "quote":
            out = quote(args.reserve_in, args.reserve_out, args.amount_in,
                        fee=args.fee, slippage_tolerance=args.slippage)
        elif args.cmd == "exact-out":
            out = {"amount_in_required": amount_in_for_out(
                args.reserve_in, args.reserve_out, args.amount_out,
                fee=args.fee)}
        elif args.cmd == "route":
            data = _load_json(args.file)
            routes = data.get("routes") if isinstance(data, dict) else data
            out = compare_routes(routes, args.amount_in, args.slippage)
        elif args.cmd == "risk":
            data = _load_json(args.file)
            out = assess(data.get("token", data) if isinstance(data, dict)
                         else data)
        elif args.cmd == "demo":
            data = _load_json(str(EXAMPLES / "synthetic_pool.json"))
            state = new_state()
            buy = paper_buy(state, data["token"], data["pool"],
                            amount_usd=50.0, price_usd=data["token"]["price_usd"])
            exits = check_exits(state, {data["token"]["symbol"]:
                                        data["demo_exit_price_usd"]})
            out = {"synthetic": True,
                   "label": "SYNTHETIC demo data -- not a real token/pool",
                   "buy": buy, "exits": exits, "report": report(state)}
            _save(args.state, state)
        elif args.cmd == "buy":
            data = _load_json(args.file)
            state = _state(args.state)
            out = paper_buy(state, data["token"], data.get("pool") or {},
                            amount_usd=args.amount_usd,
                            price_usd=data["token"]["price_usd"])
            _save(args.state, state)
        elif args.cmd == "sell":
            reject_secret_shaped(args.symbol, "symbol")
            state = _state(args.state)
            out = paper_sell(state, args.symbol, args.price_usd,
                             fraction=args.fraction)
            _save(args.state, state)
        elif args.cmd == "exits":
            state = _state(args.state)
            out = {"actions": check_exits(state, _load_json(args.file))}
            _save(args.state, state)
        elif args.cmd == "report":
            prices = _load_json(args.prices) if args.prices else None
            out = report(_state(args.state), prices)
        elif args.cmd == "gate":
            out = live_gate(_state(args.state))
        elif args.cmd == "dexscreener":
            from .dexscreener import fetch_pair, parse_pair
            if args.live:
                if not args.chain or not args.pair:
                    raise InputError("--live needs --chain and --pair")
                out = fetch_pair(args.chain, args.pair)
            elif args.file:
                out = parse_pair(_load_json(args.file))
            else:
                raise InputError("supply --file, or --live --chain --pair")
        else:  # pragma: no cover
            raise InputError(f"unknown command {args.cmd}")
    except InputError as exc:
        print(json.dumps({"error": str(exc), "paper_only": True}))
        return 2
    out = {**out, "paper_only": True, "signed": False, "sent": False,
           "note": NOTE}
    print(json.dumps(out, indent=2, default=str))
    return 0


if __name__ == "__main__":
    sys.exit(main())
