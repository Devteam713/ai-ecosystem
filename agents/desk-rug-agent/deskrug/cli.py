"""CLI: python3 -m deskrug <command> [options]
JSON on stdout. Exit 0 ok, 2 usage/input error. Paper checks only."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .common import InputError, data_source, envelope, load_json_file
from .core import check

EXAMPLES = Path(__file__).resolve().parent.parent / "examples"


def build_parser():
    p = argparse.ArgumentParser(
        prog="deskrug",
        description="Ten-Agent Trading Desk rug seat: rug/honeypot checks "
                    "over supplied contract facts. Missing = refuse.")
    sub = p.add_subparsers(dest="cmd", required=True)
    sp = sub.add_parser("check", help="check a supplied contract-facts JSON")
    sp.add_argument("file")
    sp.add_argument("--min-lp-secured-pct", type=float, default=None)
    sp.add_argument("--max-buy-tax-pct", type=float, default=None)
    sp.add_argument("--max-sell-tax-pct", type=float, default=None)
    sp.add_argument("--max-top1-pct", type=float, default=None)
    sp.add_argument("--max-top10-pct", type=float, default=None)
    sub.add_parser("demo", help="run on labeled synthetic contract facts")
    return p


def dispatch(args):
    if args.cmd == "demo":
        data = load_json_file(EXAMPLES / "synthetic_input.json")
        return {"demo": True, **check(data)}, data_source(data)
    params = {k: getattr(args, k) for k in
              ("min_lp_secured_pct", "max_buy_tax_pct", "max_sell_tax_pct",
               "max_top1_pct", "max_top10_pct")
              if getattr(args, k) is not None}
    data = load_json_file(args.file)
    return check(data, params or None), data_source(data)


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
