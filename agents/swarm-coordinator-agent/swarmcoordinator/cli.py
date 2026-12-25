"""CLI: python3 -m swarmcoordinator <command> [options]
JSON on stdout. Exit 0 ok, 2 usage/input error, no traceback."""
from __future__ import annotations

import argparse
import re
import json
import sys
from pathlib import Path

from . import board as B

AGENT = "swarm-coordinator-agent"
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
    p = argparse.ArgumentParser(prog="swarmcoordinator",
        description="Swarm coordinator: decompose, assign, track the "
                    "shared board.")
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("demo", help="labeled synthetic demo")
    sp = sub.add_parser("init", help="create a board file")
    sp.add_argument("board"); sp.add_argument("--problem", required=True)
    sp.add_argument("--subtasks", default=None,
                    help='explicit subtasks, ";" separated')
    sp.add_argument("--synthetic", action="store_true")
    sp.add_argument("--force", action="store_true",
                    help="overwrite an existing board file")
    sp = sub.add_parser("decompose",
                        help="preview decomposition, or fill an "
                             "empty board file")
    sp.add_argument("board", nargs="?", default=None)
    sp.add_argument("--problem", default=None)
    sp.add_argument("--subtasks", default=None)
    sp = sub.add_parser("assign", help="auto-assign, or assign one task")
    sp.add_argument("board"); sp.add_argument("--task", default=None)
    sp.add_argument("--owner", default=None)
    for name, help_ in [("ready", "tasks whose dependencies are done"),
                        ("escalate", "blocked/cycle detection"),
                        ("status", "board status summary")]:
        sp = sub.add_parser(name, help=help_); sp.add_argument("board")
    sp = sub.add_parser("update", help="set a task status")
    sp.add_argument("board"); sp.add_argument("--task", required=True)
    sp.add_argument("--status", required=True,
                    choices=list(B.STATUSES))
    sp.add_argument("--force", action="store_true")
    sp = sub.add_parser("propose", help="add a proposal")
    sp.add_argument("board"); sp.add_argument("--text", required=True)
    sp.add_argument("--by", default=AGENT)
    args = p.parse_args(argv)
    try:
        if args.cmd == "demo":
            b = demo_board()
            return emit({"label": "SYNTHETIC demo board",
                         "status": B.status_summary(b),
                         "ready": B.ready_tasks(b),
                         "escalation": B.escalate(b)}, b)
        if args.cmd == "init":
            if Path(args.board).exists() and not args.force:
                raise B.InputError(
                    f"{args.board} already exists (use --force)")
            b = B.new_board(args.problem, args.subtasks,
                            synthetic=args.synthetic)
            save_board(args.board, b)
            return emit({"created": args.board,
                         "status": B.status_summary(b)}, b)
        if args.cmd == "decompose":
            if args.board and Path(args.board).exists():
                b = load_board(args.board)
                if b["tasks"] and not args.subtasks:
                    return emit({"board_id": b["board_id"],
                                 "already_decomposed": True,
                                 "tasks": B.status_summary(b)["tasks"]}, b)
                dec = B.decompose(args.problem or b["problem"],
                                  args.subtasks)
                b["tasks"] = dec["tasks"]
                B.log(b, AGENT, "decompose",
                      f"{dec['template']} template")
                save_board(args.board, b)
                return emit({"board_id": b["board_id"],
                             "template": dec["template"],
                             "tasks": dec["tasks"]}, b)
            problem = args.problem or args.board
            if not problem:
                raise B.InputError(
                    "decompose needs a board file or --problem")
            dec = B.decompose(problem, args.subtasks)
            return emit({"problem": problem,
                         "template": dec["template"],
                         "tasks": dec["tasks"]})
        b = load_board(args.board)
        if args.cmd == "assign":
            if bool(args.task) != bool(args.owner):
                raise B.InputError("--task and --owner go together")
            out = B.assign_tasks(b, args.task, args.owner)
            save_board(args.board, b); return emit(out, b)
        if args.cmd == "ready":
            return emit(B.ready_tasks(b), b)
        if args.cmd == "escalate":
            out = B.escalate(b); save_board(args.board, b)
            return emit(out, b)
        if args.cmd == "status":
            return emit(B.status_summary(b), b)
        if args.cmd == "update":
            out = B.update_status(b, args.task, args.status,
                                  force=args.force)
            save_board(args.board, b); return emit(out, b)
        if args.cmd == "propose":
            out = B.add_proposal(b, args.text, args.by)
            save_board(args.board, b); return emit(out, b)
        raise B.InputError(f"unknown command {args.cmd}")
    except B.InputError as exc:
        print(json.dumps({"error": str(exc), "agent": AGENT}))
        return 2
    except Exception as exc:  # no traceback, ever
        print(json.dumps({"error": f"input error: {exc}",
                          "agent": AGENT}))
        return 2


if __name__ == "__main__":
    sys.exit(main())
