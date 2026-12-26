"""CLI: python3 -m deskchief <command> [options]
JSON on stdout. Exit 0 ok, 2 usage/input error. Paper decision only."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .common import InputError, data_source, envelope, load_json_file
from .core import RULES, decide

EXAMPLES = Path(__file__).resolve().parent.parent / "examples"


def build_parser():
    p = argparse.ArgumentParser(
        prog="deskchief",
        description="Ten-Agent Trading Desk chief: aggregate 9 seat "
                    "verdicts into one paper decision. Risk veto absolute.")
    sub = p.add_subparsers(dest="cmd", required=True)
    sp = sub.add_parser("decide", help="decide from a supplied verdicts JSON")
    sp.add_argument("file")
    sp.add_argument("--quorum", type=int, default=7)
    sp.add_argument("--min-approvals", type=int, default=6)
    sp.add_argument("--min-score", type=float, default=70.0)
    sub.add_parser("rules", help="print the decision rules")
    sub.add_parser("demo", help="run on labeled synthetic verdicts")
    return p


def dispatch(args):
    if args.cmd == "rules":
        return {"rules": RULES}, "supplied"
    if args.cmd == "demo":
        data = load_json_file(EXAMPLES / "synthetic_input.json")
        return {"demo": True, **decide(data)}, data_source(data)
    data = load_json_file(args.file)
    return decide(data, quorum=args.quorum,
                  min_approvals=args.min_approvals,
                  min_score=args.min_score), data_source(data)


def main(argv=None):
    from .common import envelope as _env  # noqa: F401  (kept explicit)
    parser = build_parser()
    args = parser.parse_args(argv)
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
