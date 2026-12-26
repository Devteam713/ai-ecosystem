# CLI: python3 -m deskrisk <command> [options]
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


from .core import AGENT, evaluate_risk, limits


def build_parser():
    p = Parser(prog="deskrisk", description="Desk risk agent: absolute "
               "veto over proposed paper trades. Never places orders.")
    sub = p.add_subparsers(dest="cmd", required=True)
    sp = sub.add_parser("evaluate", help="evaluate a supplied proposal")
    sp.add_argument("--file", default=None)
    sp.add_argument("--bankroll", type=float, default=None)
    sp.add_argument("--symbol", default=None)
    sp.add_argument("--sector", default=None)
    sp.add_argument("--notional", type=float, default=None)
    sp.add_argument("--stop-loss-pct", type=float, default=None)
    sp.add_argument("--daily-pnl-pct", type=float, default=None)
    sp.add_argument("--correlation", type=float, default=None)
    sp.add_argument("--existing-json", default=None,
                    help="JSON list of {symbol, sector, notional}")
    sub.add_parser("limits", help="show the fixed desk caps")
    sub.add_parser("demo", help="run on labeled synthetic proposal")
    return p


def dispatch(args):
    if args.cmd == "limits":
        return limits()
    if args.cmd == "demo":
        out = evaluate_risk(load_json(EXAMPLES / "synthetic_input.json"))
        return {"demo": True, "data_label": "synthetic_sample", **out}
    if args.file:
        return evaluate_risk(load_json(args.file))
    proposal = {"bankroll": args.bankroll, "symbol": args.symbol,
                "sector": args.sector, "proposed_notional": args.notional,
                "stop_loss_pct": args.stop_loss_pct,
                "daily_pnl_pct": args.daily_pnl_pct,
                "correlation_to_portfolio": args.correlation}
    if args.existing_json is not None:
        try:
            proposal["existing_positions"] = json.loads(args.existing_json)
        except json.JSONDecodeError:
            raise InputError("--existing-json is not valid JSON")
    return evaluate_risk({k: v for k, v in proposal.items()
                          if v is not None})


def main(argv=None):
    return run(argv, AGENT, build_parser, dispatch)


if __name__ == "__main__":
    raise SystemExit(main())
