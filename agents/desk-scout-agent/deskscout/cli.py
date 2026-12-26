"""CLI: python3 -m deskscout <command> [options]
JSON on stdout. Exit 0 ok, 2 usage/input error. Paper discovery only."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .common import InputError, data_source, envelope, load_json_file
from .core import STRICT_MIN_AGE_HOURS, scan

EXAMPLES = Path(__file__).resolve().parent.parent / "examples"
DEMO_NOW = "2026-12-25T12:00:00Z"  # fixed so synthetic ages are stable


def build_parser():
    p = argparse.ArgumentParser(
        prog="deskscout",
        description="Ten-Agent Trading Desk scout: fresh-launch discovery "
                    "scoring over supplied DexScreener-shaped pairs.")
    sub = p.add_subparsers(dest="cmd", required=True)
    sp = sub.add_parser("scan", help="scan a supplied pairs JSON")
    sp.add_argument("file")
    sp.add_argument("--min-age-hours", type=float, default=None,
                    help="minimum pair age (default 1 fresh-launch)")
    sp.add_argument("--strict", action="store_true",
                    help="strict mode: 24h minimum age (meme-desk rule)")
    sp.add_argument("--now", default=None,
                    help="epoch seconds/ms or ISO-8601 (default: now)")
    sp.add_argument("--min-liquidity", type=float, default=None)
    sp.add_argument("--min-volume", type=float, default=None)
    sp.add_argument("--min-market-cap", type=float, default=None)
    sub.add_parser("demo", help="run on labeled synthetic pairs")
    return p


def _floors(args):
    fl = {}
    if args.min_liquidity is not None:
        fl["min_liquidity_usd"] = args.min_liquidity
    if args.min_volume is not None:
        fl["min_volume_h24_usd"] = args.min_volume
    if args.min_market_cap is not None:
        fl["min_market_cap_usd"] = args.min_market_cap
    return fl or None


def dispatch(args):
    if args.cmd == "demo":
        data = load_json_file(EXAMPLES / "synthetic_input.json")
        return {"demo": True, **scan(data, now=DEMO_NOW)}, data_source(data)
    min_age = args.min_age_hours
    if min_age is None:
        min_age = STRICT_MIN_AGE_HOURS if args.strict else 1.0
    data = load_json_file(args.file)
    return scan(data, min_age_hours=min_age, now=args.now,
                floors=_floors(args)), data_source(data)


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
