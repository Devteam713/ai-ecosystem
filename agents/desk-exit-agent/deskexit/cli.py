# CLI: python3 -m deskexit <command> [options]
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


from .core import AGENT, evaluate_exit, scale_out_plan


def build_parser():
    p = Parser(prog="deskexit", description="Desk exit agent: TP+40 / "
               "trailing-35 / stop-20 / 72h on supplied paper positions. "
               "Never places orders.")
    sub = p.add_subparsers(dest="cmd", required=True)
    sp = sub.add_parser("evaluate", help="evaluate a supplied position")
    sp.add_argument("--file", default=None)
    sp.add_argument("--symbol", default=None)
    sp.add_argument("--side", default="long", choices=["long", "short"])
    sp.add_argument("--entry", type=float, default=None)
    sp.add_argument("--current", type=float, default=None)
    sp.add_argument("--peak", type=float, default=None)
    sp.add_argument("--qty", type=float, default=None)
    sp.add_argument("--held-hours", type=float, default=None)
    sp = sub.add_parser("plan", help="partial scale-out plan")
    sp.add_argument("--entry", type=float, required=True)
    sp.add_argument("--qty", type=float, required=True)
    sp.add_argument("--side", default="long", choices=["long", "short"])
    sub.add_parser("demo", help="run on labeled synthetic position")
    return p


def dispatch(args):
    if args.cmd == "demo":
        out = evaluate_exit(load_json(EXAMPLES / "synthetic_input.json"))
        return {"demo": True, "data_label": "synthetic_sample", **out}
    if args.cmd == "plan":
        return scale_out_plan(args.entry, args.qty, args.side)
    if args.file:
        return evaluate_exit(load_json(args.file))
    pos = {"symbol": args.symbol, "side": args.side,
           "entry_price": args.entry, "current_price": args.current,
           "peak_price": args.peak, "qty": args.qty,
           "held_hours": args.held_hours}
    return evaluate_exit({k: v for k, v in pos.items() if v is not None})


def main(argv=None):
    return run(argv, AGENT, build_parser, dispatch)


if __name__ == "__main__":
    raise SystemExit(main())
