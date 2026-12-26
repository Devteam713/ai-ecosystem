"""CLI: python3 -m desksniper <command> [options]
JSON on stdout. Exit 0 ok, 2 usage/input error. Paper quote only."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .common import InputError, data_source, envelope, load_json_file
from .core import quote

EXAMPLES = Path(__file__).resolve().parent.parent / "examples"


def build_parser():
    p = argparse.ArgumentParser(
        prog="desksniper",
        description="Ten-Agent Trading Desk sniper: AMM entry quote inside "
                    "desk caps (1% position / 5% token / 15% desk).")
    sub = p.add_subparsers(dest="cmd", required=True)
    sp = sub.add_parser("quote", help="quote a supplied entry request JSON")
    sp.add_argument("file")
    sp.add_argument("--max-price-impact-pct", type=float, default=None)
    sp.add_argument("--max-premium-pct", type=float, default=None)
    sp.add_argument("--slippage-tolerance-pct", type=float, default=None)
    sub.add_parser("demo", help="run on a labeled synthetic quote request")
    return p


def dispatch(args):
    if args.cmd == "demo":
        data = load_json_file(EXAMPLES / "synthetic_input.json")
        return {"demo": True, **quote(data)}, data_source(data)
    params = {k: getattr(args, k) for k in
              ("max_price_impact_pct", "max_premium_pct",
               "slippage_tolerance_pct") if getattr(args, k) is not None}
    data = load_json_file(args.file)
    return quote(data, params or None), data_source(data)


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
