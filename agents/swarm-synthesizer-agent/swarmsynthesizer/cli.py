"""CLI: python3 -m swarmsynthesizer <command> [options]
JSON on stdout. Exit 0 ok, 2 usage/input error, no traceback."""
from __future__ import annotations

import argparse
import re
import json
import sys
from pathlib import Path

from . import board as B

AGENT = "swarm-synthesizer-agent"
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
    p = argparse.ArgumentParser(prog="swarmsynthesizer",
        description="Swarm synthesizer: weighted consensus and final "
                    "synthesis from the shared board.")
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("demo", help="labeled synthetic demo")
    for name, help_ in [("consensus", "weighted proposal consensus"),
                        ("synthesize", "final answer from done tasks"),
                        ("blockers", "unresolved blockers")]:
        sp = sub.add_parser(name, help=help_); sp.add_argument("board")
    sp = sub.add_parser("propose", help="add a proposal")
    sp.add_argument("board"); sp.add_argument("--text", required=True)
    sp.add_argument("--by", default=AGENT)
    sp = sub.add_parser("vote", help="vote on a proposal (0-10)")
    sp.add_argument("board"); sp.add_argument("--proposal", required=True)
    sp.add_argument("--agent", default=AGENT)
    sp.add_argument("--score", type=float, required=True)
    args = p.parse_args(argv)
    try:
        if args.cmd == "demo":
            b = demo_board()
            return emit({"label": "SYNTHETIC demo board",
                         "consensus": B.consensus(b),
                         "synthesis": B.synthesize(b),
                         "blockers": B.blockers_summary(b)}, b)
        b = load_board(args.board)
        if args.cmd == "consensus":
            return emit(B.consensus(b), b)
        if args.cmd == "synthesize":
            return emit(B.synthesize(b), b)
        if args.cmd == "blockers":
            return emit(B.blockers_summary(b), b)
        if args.cmd == "propose":
            out = B.add_proposal(b, args.text, args.by)
            save_board(args.board, b); return emit(out, b)
        if args.cmd == "vote":
            out = B.add_vote(b, args.proposal, args.agent, args.score)
            save_board(args.board, b); return emit(out, b)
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
