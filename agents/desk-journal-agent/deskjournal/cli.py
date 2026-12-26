# CLI: python3 -m deskjournal <command> [options]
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


from .core import (AGENT, append_entry, demo_chain, load_entries,
                   pnl_report, verify_entries)


def build_parser():
    p = Parser(prog="deskjournal", description="Desk journal agent: "
               "hash-chained paper verdict log and P&L accounting. "
               "Append-only; never signs or sends.")
    sub = p.add_subparsers(dest="cmd", required=True)
    sp = sub.add_parser("append", help="append an entry to the journal")
    sp.add_argument("--file", required=True)
    sp.add_argument("--type", required=True,
                    choices=["verdict", "trade_open", "trade_close", "note"])
    sp.add_argument("--symbol", default=None)
    sp.add_argument("--agent", default=None)
    sp.add_argument("--verdict", default=None)
    sp.add_argument("--reason", default=None)
    sp.add_argument("--pnl-usd", type=float, default=None)
    sp.add_argument("--timestamp", default=None)
    sp.add_argument("--data-json", default=None)
    for cmd, helptext in (("verify", "verify the hash chain"),
                          ("pnl", "paper P&L accounting (valid chain only)")):
        sp = sub.add_parser(cmd, help=helptext)
        sp.add_argument("--file", required=True)
    sub.add_parser("demo", help="synthetic in-memory chain demo")
    return p


def dispatch(args):
    if args.cmd == "demo":
        return {"demo": True, **demo_chain()}
    if args.cmd == "verify":
        return verify_entries(load_entries(args.file))
    if args.cmd == "pnl":
        return pnl_report(load_entries(args.file))
    fields = {"type": args.type, "symbol": args.symbol,
              "agent": args.agent, "verdict": args.verdict,
              "reason": args.reason, "pnl_usd": args.pnl_usd,
              "timestamp": args.timestamp}
    if args.data_json is not None:
        try:
            fields["data"] = json.loads(args.data_json)
        except json.JSONDecodeError:
            raise InputError("--data-json is not valid JSON")
    return append_entry(args.file,
                        {k: v for k, v in fields.items() if v is not None})


def main(argv=None):
    return run(argv, AGENT, build_parser, dispatch)


if __name__ == "__main__":
    raise SystemExit(main())
