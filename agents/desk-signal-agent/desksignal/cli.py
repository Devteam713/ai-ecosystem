# CLI: python3 -m desksignal <command> [options]
# JSON on stdout. Exit 0 ok, 2 usage/input error, no traceback.
# Paper-first: nothing is placed, signed, sent, or posted.

import argparse
import json
import sys
from pathlib import Path
from .core import InputError, envelope, load_json, reject_secret_shaped

EXAMPLES = Path(__file__).resolve().parent.parent / "examples"


class Parser(argparse.ArgumentParser):
    def error(self, message):
        raise InputError("usage error: " + message)


def run(argv, agent, build_parser, dispatch):
    try:
        for a in (argv if argv is not None else sys.argv[1:]):
            reject_secret_shaped(str(a), "arguments")
        args = build_parser().parse_args(argv)
        out = dispatch(args)
        print(json.dumps(out, indent=2, default=str))
        return 0
    except InputError as e:
        print(json.dumps(envelope(agent, ok=False, error=str(e)), indent=2))
        return 2
    except Exception as e:  # no traceback contract
        print(json.dumps(envelope(agent, ok=False,
                                  error="input error: " + type(e).__name__),
                         indent=2))
        return 2


from .core import AGENT, evaluate_signal


def build_parser():
    p = Parser(prog="desksignal", description="Desk signal agent: score "
               "supplied paper candidates; refuse overextended/expired/"
               "illiquid. Never places orders.")
    sub = p.add_subparsers(dest="cmd", required=True)
    sp = sub.add_parser("evaluate", help="score a supplied candidate")
    sp.add_argument("--file", default=None)
    sp.add_argument("--symbol", default=None)
    sp.add_argument("--price", type=float, default=None)
    sp.add_argument("--momentum-pct", type=float, default=None)
    sp.add_argument("--volume-ratio", type=float, default=None)
    sp.add_argument("--liquidity-usd", type=float, default=None)
    sp.add_argument("--liquidity-trend-pct", type=float, default=None)
    sp.add_argument("--spread-pct", type=float, default=None)
    sp.add_argument("--age-minutes", type=float, default=None)
    sp.add_argument("--ttl-minutes", type=float, default=30.0)
    sp.add_argument("--min-liquidity", type=float, default=25000.0)
    sub.add_parser("demo", help="run on labeled synthetic candidate")
    return p


def dispatch(args):
    if args.cmd == "demo":
        out = evaluate_signal(load_json(EXAMPLES / "synthetic_input.json"))
        return {"demo": True, "data_label": "synthetic_sample", **out}
    if args.file:
        return evaluate_signal(load_json(args.file), args.ttl_minutes,
                               args.min_liquidity)
    c = {"symbol": args.symbol, "price": args.price,
         "momentum_pct": args.momentum_pct,
         "volume_ratio": args.volume_ratio,
         "liquidity_usd": args.liquidity_usd,
         "liquidity_trend_pct": args.liquidity_trend_pct,
         "spread_pct": args.spread_pct,
         "signal_age_minutes": args.age_minutes}
    return evaluate_signal({k: v for k, v in c.items() if v is not None},
                           args.ttl_minutes, args.min_liquidity)


def main(argv=None):
    return run(argv, AGENT, build_parser, dispatch)


if __name__ == "__main__":
    raise SystemExit(main())
