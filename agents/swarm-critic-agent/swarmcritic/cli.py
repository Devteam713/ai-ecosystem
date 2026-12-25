"""CLI: python3 -m swarmcritic <command> [options]
JSON on stdout. Exit 0 ok, 2 usage/input error, no traceback."""
from __future__ import annotations

import argparse
import re
import json
import sys
from pathlib import Path

from . import board as B

AGENT = "swarm-critic-agent"
NOTE = ("Problem-Solving Swarm (Technology): works only on the shared "
        "board JSON supplied by Erik/siblings. Missing data is "
        "unavailable, never invented. Synthetic demo data is labeled "
        "synthetic. No network, no subprocess in agent code.")


def load_board(path):
    B.reject_secret_shaped(path, "path")
    try:
        text = Path(path).read_text()
    except OSError as exc:
        raise B.InputError(f"cannot read {path}: {exc.strerror or exc}")
    if not text.strip():
        raise B.InputError(f"{path} is empty")
    B.reject_secret_shaped(text, path)
    try:
        data = json.loads(text)
    except json.JSONDecodeError as exc:
        raise B.InputError(f"{path} is not valid JSON: {exc.msg}")
    return B.validate_board(data)


def save_board(path, board):
    Path(path).write_text(json.dumps(board, indent=2) + "\n")


def emit(out, board=None):
    env = {"agent": AGENT, "department": "Technology",
           "team": "Problem-Solving Swarm",
           "synthetic": bool(board and board.get("synthetic")),
           "note": NOTE}
    print(json.dumps({**out, **env}, indent=2, default=str))
    return 0


def demo_board():
    return B.synthetic_board()


def main(argv=None):

    # Refuse secret-shaped argv before argparse can echo it in usage errors.
    _argv = list(sys.argv[1:] if argv is None else argv)
    _joined = " ".join(_argv)
    if re.search(r"(?i)(api[_-]?key|secret|password|private[_-]?key|seed phrase)\s*[:=]|sk-[A-Za-z0-9]{8,}|gh[pousr]_[A-Za-z0-9]{8,}|-----BEGIN", _joined):
        print(json.dumps({"error": "secret-shaped input refused", "echoed": False}))
        return 2
    p = argparse.ArgumentParser(prog="swarmcritic",
        description="Swarm critic: rubric critique, verification, "
                    "proposal debate on the shared board.")
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("demo", help="labeled synthetic demo")
    sp = sub.add_parser("critique", help="critique a task (0-10)")
    sp.add_argument("board"); sp.add_argument("--task", required=True)
    sp.add_argument("--score", type=float, default=None)
    sp.add_argument("--note", required=True)
    sp.add_argument("--by", default=AGENT)
    sp.add_argument("--evidence-score", type=float, default=None)
    sp.add_argument("--logic-score", type=float, default=None)
    sp.add_argument("--risk-score", type=float, default=None)
    for name, help_ in [("verify", "unsupported claims + violations"),
                        ("debate", "proposal scoring")]:
        sp = sub.add_parser(name, help=help_); sp.add_argument("board")
    args = p.parse_args(argv)
    try:
        if args.cmd == "demo":
            b = demo_board()
            return emit({"label": "SYNTHETIC demo board",
                         "verify": B.verify(b),
                         "debate": B.debate(b)}, b)
        b = load_board(args.board)
        if args.cmd == "critique":
            rubric = None
            if args.score is None:
                rubric = B.rubric_score(args.evidence_score,
                                        args.logic_score,
                                        args.risk_score)
                score = rubric["score"]
            else:
                score = args.score
            out = B.add_critique(b, args.task, score, args.note,
                                 by=args.by)
            if rubric:
                out["rubric"] = rubric
            save_board(args.board, b); return emit(out, b)
        if args.cmd == "verify":
            return emit(B.verify(b), b)
        if args.cmd == "debate":
            return emit(B.debate(b), b)
        raise B.InputError(f"unknown command {args.cmd}")
    except B.InputError as exc:
        print(json.dumps({"error": str(exc), "agent": AGENT}))
        return 2
    except Exception as exc:
        print(json.dumps({"error": f"input error: {exc}",
                          "agent": AGENT}))
        return 2


if __name__ == "__main__":
    sys.exit(main())
