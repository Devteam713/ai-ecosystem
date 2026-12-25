"""CLI: python3 -m consensus <command> [options]
JSON on stdout. Exit 0 ok, 2 usage/input error, no traceback.
Secret-shaped input refused without echo. No network."""
from __future__ import annotations

import argparse
import re
import json
import sys

from .finality import fork_choice, quorum
from .guard import InputError, load_json_file
from .pos import selection_probabilities, simulate_selection, \
    slashing_conditions
from .pow import (difficulty_from_target, retarget, target_from_difficulty,
                  time_to_block)

NOTE = ("Consensus arithmetic over supplied parameters. PoS selection "
        "is a labeled synthetic seeded simulation, not a real chain's "
        "schedule. No network, no keys.")
DEMO_VALIDATORS = [{"id": "synthetic-validator-a", "stake": 32},
                   {"id": "synthetic-validator-b", "stake": 64},
                   {"id": "synthetic-validator-c", "stake": 32}]


def main(argv=None):

    # Refuse secret-shaped argv before argparse can echo it in usage errors.
    _argv = list(sys.argv[1:] if argv is None else argv)
    _joined = " ".join(_argv)
    if re.search(r"(?i)(api[_-]?key|secret|password|private[_-]?key|seed phrase)\s*[:=]|sk-[A-Za-z0-9]{8,}|gh[pousr]_[A-Za-z0-9]{8,}|-----BEGIN", _joined):
        print(json.dumps({"error": "secret-shaped input refused", "echoed": False}))
        return 2
    p = argparse.ArgumentParser(prog="consensus",
                                description="PoW/PoS/finality arithmetic.")
    sub = p.add_subparsers(dest="cmd", required=True)
    sp = sub.add_parser("target", help="difficulty -> target")
    sp.add_argument("--difficulty", type=float, required=True)
    sp = sub.add_parser("difficulty", help="target hex -> difficulty")
    sp.add_argument("--target", required=True)
    sp = sub.add_parser("time-to-block", help="hashrate -> expected time")
    sp.add_argument("--difficulty", type=float, required=True)
    sp.add_argument("--hashrate", type=float, required=True,
                    help="hashes per second")
    sp = sub.add_parser("retarget", help="difficulty adjustment (4x clamp)")
    sp.add_argument("--difficulty", type=float, required=True)
    sp.add_argument("--actual-timespan", type=float, required=True)
    sp.add_argument("--target-timespan", type=float, required=True)
    sp = sub.add_parser("quorum", help="2/3 finality quorum")
    sp.add_argument("--total-weight", type=int, required=True)
    sp.add_argument("--attested-weight", type=int, default=None)
    sp = sub.add_parser("pos", help="validator selection (JSON file)")
    sp.add_argument("file", help='{"validators": [{"id","stake"}]}')
    sp.add_argument("--slots", type=int, default=20)
    sp.add_argument("--seed", type=int, default=713)
    sp = sub.add_parser("fork-choice", help="heaviest chain (JSON file)")
    sp.add_argument("file", help='{"chains": [...]}')
    sub.add_parser("slashing", help="slashing conditions explainer")
    sub.add_parser("demo", help="labeled synthetic demo")
    args = p.parse_args(argv)
    try:
        if args.cmd == "target":
            out = target_from_difficulty(args.difficulty)
        elif args.cmd == "difficulty":
            out = difficulty_from_target(args.target)
        elif args.cmd == "time-to-block":
            out = time_to_block(args.difficulty, args.hashrate)
        elif args.cmd == "retarget":
            out = retarget(args.difficulty, args.actual_timespan,
                           args.target_timespan)
        elif args.cmd == "quorum":
            out = quorum(args.total_weight, args.attested_weight)
        elif args.cmd == "pos":
            d = load_json_file(args.file)
            vals = d.get("validators") if isinstance(d, dict) else d
            out = {"probabilities": selection_probabilities(vals),
                   "simulation": simulate_selection(vals, args.slots,
                                                    args.seed)}
        elif args.cmd == "fork-choice":
            d = load_json_file(args.file)
            out = fork_choice(d.get("chains") if isinstance(d, dict)
                              else d)
        elif args.cmd == "slashing":
            out = slashing_conditions()
        elif args.cmd == "demo":
            out = {"synthetic": True,
                   "label": "SYNTHETIC demo parameters -- not a real "
                            "chain or validator set",
                   "pow": time_to_block(1_000_000, 1e12),
                   "retarget": retarget(1_000_000, 1_008_000, 1_209_600),
                   "quorum": quorum(128, attested_weight=90),
                   "pos_simulation": simulate_selection(
                       DEMO_VALIDATORS, slots=20, seed=713),
                   "fork_choice": fork_choice([
                       {"id": "synthetic-chain-a",
                        "blocks": [{"weight": 10}] * 5},
                       {"id": "synthetic-chain-b",
                        "blocks": [{"weight": 9}] * 6}])}
        else:  # pragma: no cover
            raise InputError(f"unknown command {args.cmd}")
    except InputError as exc:
        print(json.dumps({"error": str(exc)}))
        return 2
    except Exception as exc:
        print(json.dumps({"error": f"input error ({type(exc).__name__})"}))
        return 2
    print(json.dumps({**out, "note": NOTE}, indent=2, default=str))
    return 0


if __name__ == "__main__":
    sys.exit(main())
