"""CLI. JSON on stdout, exit 0 ok / 2 input error. Paper only.

Secret-shaped argv is refused before argparse can echo it."""
import argparse, json, sys
from .core import render_markdown, scan
from .engine import InputError, reject_secret_shaped

def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    try:
        for a in argv:
            reject_secret_shaped(a, "argument")
    except InputError as e:
        print(f"error: {e}", file=sys.stderr); return 2
    p = argparse.ArgumentParser(
        prog="opportunityscanner",
        description="Erik's personal opportunity scanner: broad-universe "
                    "walk-forward strategy scan. Paper only, no orders.")
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("demo", help="synthetic labeled scan (small universe)")
    s = sub.add_parser("scan", help="scan the universe")
    s.add_argument("--live", action="store_true",
                   help="fetch public Kraken + Yahoo daily data (no key)")
    s.add_argument("--crypto-only", action="store_true")
    s.add_argument("--equities-only", action="store_true")
    s.add_argument("--top", type=int, default=15)
    s.add_argument("--markdown", action="store_true")
    a = p.parse_args(argv)
    try:
        if a.cmd == "demo":
            out = scan(live=False, crypto={"BTC": "XBTUSD", "ETH": "ETHUSD"},
                       equities=["NVDA", "SPY"])
        else:
            out = scan(live=a.live,
                       crypto={} if a.equities_only else None,
                       equities=[] if a.crypto_only else None,
                       top_n=a.top)
    except (InputError, ValueError, OSError) as e:
        print(f"error: {e}", file=sys.stderr); return 2
    print(render_markdown(out) if getattr(a, "markdown", False)
          else json.dumps(out, indent=2, default=str))
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
