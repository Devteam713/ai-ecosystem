# CLI: python3 -m desksentiment <command> [options]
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


from .core import AGENT, evaluate_sentiment


def build_parser():
    p = Parser(prog="desksentiment", description="Desk sentiment agent: "
               "analysis only over supplied social metrics. It never "
               "posts, shills, or promotes externally.")
    sub = p.add_subparsers(dest="cmd", required=True)
    sp = sub.add_parser("evaluate", help="evaluate supplied metrics")
    sp.add_argument("--file", default=None)
    sp.add_argument("--symbol", default=None)
    for flag in ("mentions", "mentions-baseline", "unique-authors",
                 "total-posts", "bot-share-pct", "repeated-text-share-pct",
                 "new-account-share-pct", "top-author-share-pct",
                 "positive", "negative", "neutral"):
        sp.add_argument("--" + flag, type=float, default=None)
    sub.add_parser("demo", help="run on labeled synthetic metrics")
    return p


def dispatch(args):
    if args.cmd == "demo":
        out = evaluate_sentiment(load_json(EXAMPLES / "synthetic_input.json"))
        return {"demo": True, "data_label": "synthetic_sample", **out}
    if args.file:
        return evaluate_sentiment(load_json(args.file))
    m = {"symbol": args.symbol, "mentions": args.mentions,
         "mentions_baseline": args.mentions_baseline,
         "unique_authors": args.unique_authors,
         "total_posts": args.total_posts,
         "bot_share_pct": args.bot_share_pct,
         "repeated_text_share_pct": args.repeated_text_share_pct,
         "new_account_share_pct": args.new_account_share_pct,
         "top_author_share_pct": args.top_author_share_pct,
         "positive": args.positive, "negative": args.negative,
         "neutral": args.neutral}
    return evaluate_sentiment({k: v for k, v in m.items() if v is not None})


def main(argv=None):
    return run(argv, AGENT, build_parser, dispatch)


if __name__ == "__main__":
    raise SystemExit(main())
