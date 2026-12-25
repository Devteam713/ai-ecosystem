"""CLI: python3 -m zkconcepts <command> [options]
JSON on stdout. Exit 0 ok, 2 usage/input error, no traceback.
proof_generated is ALWAYS false: no fake proofs, ever."""
from __future__ import annotations

import argparse
import re
import json
import sys

from .circuit import check_circuit
from .cost import estimate_cost, soundness_error
from .glossary import explain, setup_comparison
from .guard import InputError, load_json_file

NOTE = ("ZK concepts + witness checking + labeled cost model. "
        "proof_generated is always false -- this agent never "
        "generates proofs. Real witnesses are secrets; demo witness "
        "is synthetic.")
DEMO = {"gates": [{"op": "mul", "a": "x", "b": "x", "c": "x2"},
                  {"op": "add", "a": "x2", "b": "x", "c": "y"},
                  {"op": "add", "a": "y", "b": "five", "c": "out"}],
        "witness": {"x": 3, "x2": 9, "y": 12, "five": 5, "out": 17}}


def main(argv=None):

    # Refuse secret-shaped argv before argparse can echo it in usage errors.
    _argv = list(sys.argv[1:] if argv is None else argv)
    _joined = " ".join(_argv)
    if re.search(r"(?i)(api[_-]?key|secret|password|private[_-]?key|seed phrase)\s*[:=]|sk-[A-Za-z0-9]{8,}|gh[pousr]_[A-Za-z0-9]{8,}|-----BEGIN", _joined):
        print(json.dumps({"error": "secret-shaped input refused", "echoed": False}))
        return 2
    p = argparse.ArgumentParser(prog="zkconcepts",
                                description="ZK concepts (no proofs).")
    sub = p.add_subparsers(dest="cmd", required=True)
    sp = sub.add_parser("explain")
    sp.add_argument("topic", nargs="?", default=None)
    sp = sub.add_parser("check", help="circuit witness check (JSON file)")
    sp.add_argument("file",
                    help='{"gates": [...], "witness": {...}, '
                         '"field_prime": optional}')
    sp = sub.add_parser("cost", help="constraint-count cost estimate")
    sp.add_argument("--mul-gates", type=int, required=True)
    sp.add_argument("--add-gates", type=int, default=0)
    sp = sub.add_parser("soundness", help="soundness error estimate")
    sp.add_argument("--field-bits", type=int, required=True)
    sp.add_argument("--degree", type=int, default=1)
    sp.add_argument("--repetitions", type=int, default=1)
    sub.add_parser("setups", help="setup/system comparison")
    sub.add_parser("demo", help="labeled synthetic demo")
    args = p.parse_args(argv)
    try:
        if args.cmd == "explain":
            out = explain(args.topic)
        elif args.cmd == "check":
            d = load_json_file(args.file)
            if not isinstance(d, dict):
                raise InputError("check file must be a JSON object")
            out = check_circuit(d.get("gates"), d.get("witness"),
                                d.get("field_prime"))
        elif args.cmd == "cost":
            out = estimate_cost(args.mul_gates, args.add_gates)
        elif args.cmd == "soundness":
            out = soundness_error(args.field_bits, args.degree,
                                  args.repetitions)
        elif args.cmd == "setups":
            out = setup_comparison()
        elif args.cmd == "demo":
            out = {"synthetic": True,
                   "label": "SYNTHETIC demo circuit/witness (x=3, "
                            "out=x^2+x+5=17) -- not a real statement",
                   "check": check_circuit(DEMO["gates"],
                                          DEMO["witness"]),
                   "cost": estimate_cost(1, 2),
                   "soundness": soundness_error(254, degree=2,
                                                repetitions=1),
                   "concept": explain("witness")}
        else:  # pragma: no cover
            raise InputError(f"unknown command {args.cmd}")
    except InputError as exc:
        print(json.dumps({"error": str(exc),
                          "proof_generated": False}))
        return 2
    except Exception as exc:
        print(json.dumps({"error": f"input error ({type(exc).__name__})",
                          "proof_generated": False}))
        return 2
    print(json.dumps({**out, "proof_generated": False, "note": NOTE},
                     indent=2, default=str))
    return 0


if __name__ == "__main__":
    sys.exit(main())
