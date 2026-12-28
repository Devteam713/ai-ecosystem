
"""CLI: python3 -m devsecops_supply_chain demo | analyze file.json [--as-of YYYY-MM-DD]
JSON on stdout. Exit 0 ok (unavailable reported in-band), 2 usage/input
error with a clean error on stderr. Defensive, authorized-target only:
analyzes files the operator supplies; connects to nothing, changes
nothing. Secret-shaped argv is refused before parsing and never echoed."""
from __future__ import annotations
import argparse, json, sys
from datetime import date
from pathlib import Path
from .common import IngestError, load_supplied, secret_shape
from .core import analyze

EXAMPLES = Path(__file__).resolve().parent.parent / "examples"
DEMO_AS_OF = date(2026, 12, 27)  # fixed so the synthetic demo is stable

def main(argv=None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    if any(secret_shape(a) for a in argv):
        print("error: secret-shaped argument refused (value not echoed)", file=sys.stderr)
        return 2
    p = argparse.ArgumentParser(prog="devsecops_supply_chain", description="Defensive supply-chain evidence review over supplied JSON (authorized targets only).")
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("demo", help="labeled synthetic sample, end to end")
    sp = sub.add_parser("analyze", help="analyze a supplied JSON file")
    sp.add_argument("file", help="supplied JSON file")
    sp.add_argument("--as-of", default=None, help="YYYY-MM-DD (default: today)")
    args = p.parse_args(argv)
    try:
        if args.cmd == "demo":
            data, synthetic = load_supplied(EXAMPLES / "synthetic.json")
            result = analyze(data, as_of=DEMO_AS_OF, synthetic=synthetic)
            result = {"demo": True, **result}
        else:
            as_of = date.fromisoformat(args.as_of) if args.as_of else date.today()
            data, synthetic = load_supplied(args.file)
            result = analyze(data, as_of=as_of, synthetic=synthetic)
    except IngestError as e:
        print("error: " + str(e), file=sys.stderr)
        return 2
    except ValueError:
        print("error: --as-of must be YYYY-MM-DD", file=sys.stderr)
        return 2
    print(json.dumps(result, indent=2, default=str))
    return 0
