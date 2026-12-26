"""CLI: python3 -m deskwhale <command> [options]
JSON on stdout. Exit 0 ok, 2 usage/input error. Paper analysis only."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .common import InputError, data_source, envelope, load_json_file
from .core import analyze

EXAMPLES = Path(__file__).resolve().parent.parent / "examples"


def build_parser():
    p = argparse.ArgumentParser(
        prog="deskwhale",
        description="Ten-Agent Trading Desk whale seat: flow, concentration, "
                    "and labeled wash heuristics over supplied transactions.")
    sub = p.add_subparsers(dest="cmd", required=True)
    sp = sub.add_parser("analyze", help="analyze a supplied transactions JSON")
    sp.add_argument("file")
    sp.add_argument("--whale-trade-usd", type=float, default=10000.0)
    sub.add_parser("demo", help="run on labeled synthetic transactions")
    return p


def dispatch(args):
    if args.cmd == "demo":
        data = load_json_file(EXAMPLES / "synthetic_input.json")
        return {"demo": True, **analyze(data)}, data_source(data)
    data = load_json_file(args.file)
    return analyze(data, whale_trade_usd=args.whale_trade_usd), \
        data_source(data)


def main(argv=None):
    args = build_parser().parse_args(argv)
    try:
        out, source = dispatch(args)
        print(json.dumps(envelope(out, source), indent=2, default=str))
        return 0
    except InputError as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    except (OSError, ValueError, KeyError, TypeError) as e:
        print(f"error: invalid input ({type(e).__name__})", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
