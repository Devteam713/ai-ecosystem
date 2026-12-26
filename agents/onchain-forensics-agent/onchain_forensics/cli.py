"""CLI: python3 -m onchain_forensics <command> [options]
JSON on stdout. Exit 0 ok, 2 usage/input error, no traceback.
Supplied graph only: no live chain fetching, no deanonymization."""
from __future__ import annotations

import argparse
import re
import json
import sys
from pathlib import Path

from .graph import fan_analysis, parse_graph, trace_flow
from .guard import InputError, load_json_file
from .heuristics import (common_input_clusters, peel_chains, risk_flags)

EXAMPLES = Path(__file__).resolve().parent.parent / "examples"
NOTE = ("Defensive heuristics over the supplied graph only. "
        "heuristic_not_proof: findings are not proof of ownership, "
        "identity, or wrongdoing. No live chain data fetched.")


def _txs(path):
    return parse_graph(load_json_file(path))


def main(argv=None):

    # Refuse secret-shaped argv before argparse can echo it in usage errors.
    _argv = list(sys.argv[1:] if argv is None else argv)
    _joined = " ".join(_argv)
    if re.search(r"(?i)(api[_-]?key|secret|password|private[_-]?key|seed phrase)\s*[:=]|sk-[A-Za-z0-9]{8,}|gh[pousr]_[A-Za-z0-9]{8,}|-----BEGIN", _joined):
        print(json.dumps({"error": "secret-shaped input refused", "echoed": False}))
        return 2
    p = argparse.ArgumentParser(
        prog="onchain_forensics",
        description="Supplied tx-graph heuristics (defensive).")
    sub = p.add_subparsers(dest="cmd", required=True)
    for name, help_text in (
            ("analyze", "fan-in/out + clusters + peel + flags"),
            ("fan", "fan-in/out analysis"),
            ("clusters", "common-input clustering heuristic"),
            ("peel", "peel-chain heuristic"),
            ("flags", "structural risk flags (heuristic)")):
        sp = sub.add_parser(name, help=help_text)
        sp.add_argument("file", help='{"transactions": [...]}')
    sp = sub.add_parser("trace", help="BFS flow trace from an address")
    sp.add_argument("file")
    sp.add_argument("--address", required=True)
    sp.add_argument("--direction", choices=("forward", "backward"),
                    default="forward")
    sp.add_argument("--max-depth", type=int, default=10)
    sub.add_parser("demo", help="labeled synthetic demo")
    args = p.parse_args(argv)
    try:
        if args.cmd == "demo":
            txs = parse_graph(load_json_file(
                str(EXAMPLES / "synthetic_graph.json")))
            out = {"synthetic": True,
                   "label": "SYNTHETIC demo graph -- invented "
                            "addresses/amounts, not real chain data",
                   "fan": fan_analysis(txs),
                   "clusters": common_input_clusters(txs),
                   "peel": peel_chains(txs),
                   "flags": risk_flags(txs),
                   "trace": trace_flow(txs, "synthetic-addr-A")}
        elif args.cmd == "analyze":
            txs = _txs(args.file)
            out = {"fan": fan_analysis(txs),
                   "clusters": common_input_clusters(txs),
                   "peel": peel_chains(txs), "flags": risk_flags(txs)}
        elif args.cmd == "fan":
            out = fan_analysis(_txs(args.file))
        elif args.cmd == "clusters":
            out = common_input_clusters(_txs(args.file))
        elif args.cmd == "peel":
            out = peel_chains(_txs(args.file))
        elif args.cmd == "flags":
            out = risk_flags(_txs(args.file))
        elif args.cmd == "trace":
            out = trace_flow(_txs(args.file), args.address,
                             args.max_depth, args.direction)
        else:  # pragma: no cover
            raise InputError(f"unknown command {args.cmd}")
    except InputError as exc:
        print(json.dumps({"error": str(exc),
                          "heuristic_not_proof": True}))
        return 2
    except Exception as exc:
        print(json.dumps({"error": f"input error ({type(exc).__name__})",
                          "heuristic_not_proof": True}))
        return 2
    print(json.dumps({**out, "heuristic_not_proof": True,
                      "live_chain_fetched": False, "note": NOTE},
                     indent=2, default=str))
    return 0


if __name__ == "__main__":
    sys.exit(main())
