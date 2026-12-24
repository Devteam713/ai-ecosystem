"""CLI: python3 -m learncore [--home DIR] <command> ...

Commands: log, feedback, lessons, adapt, drift, report, curriculum,
fleet, demo. JSON on stdout except `report` (Markdown by default).
Exit codes: 0 ok, 2 usage/input error with a clean `error: ...`.
Home defaults to $LEARNCORE_HOME or ./.learncore.
"""
from __future__ import annotations

import argparse
import json
import sys

from .adaptation import adapt, define_param, read_audit, read_params
from .curriculum import add_task, complete_task, due_tasks, read_curriculum
from .demo import run_demo
from .drift import detect_drift
from .experience import log_experience, record_feedback
from .fleet import fleet_status, read_fleet, register_agent
from .lessons import extract_lessons, read_lessons
from .reports import render_markdown, training_report
from .store import LearnCoreError, resolve_home


def _parse_metrics(pairs) -> dict:
    metrics = {}
    for pair in pairs or []:
        if "=" not in pair:
            raise LearnCoreError(f"--metric expects key=value, got {pair!r}")
        key, raw = pair.split("=", 1)
        try:
            metrics[key] = float(raw)
        except ValueError:
            metrics[key] = raw
    return metrics


def _parse_define(spec: str, kind: str) -> dict:
    """name=value:min:max:step[:direction]"""
    if "=" not in spec:
        raise LearnCoreError(
            f"--define expects name=value:min:max:step[:direction], got {spec!r}")
    name, rest = spec.split("=", 1)
    parts = rest.split(":")
    if len(parts) not in (4, 5):
        raise LearnCoreError(
            f"--define expects name=value:min:max:step[:direction], got {spec!r}")
    try:
        value, minimum, maximum, step = map(float, parts[:4])
        direction = int(parts[4]) if len(parts) == 5 else 1
    except ValueError as e:
        raise LearnCoreError(f"bad --define numbers in {spec!r}") from e
    return {"name": name, "value": value, "minimum": minimum,
            "maximum": maximum, "step": step, "kind": kind,
            "direction": direction}


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(
        prog="learncore",
        description="Feedback-driven agent learning core (bounded "
                    "parameter adaptation, lessons, drift, curriculum). "
                    "Not ML/neural training.")
    p.add_argument("--home", default=None,
                   help="data directory (default $LEARNCORE_HOME or .learncore)")
    sub = p.add_subparsers(dest="cmd", required=True)

    sp = sub.add_parser("log", help="append an experience")
    sp.add_argument("agent"); sp.add_argument("task")
    sp.add_argument("--outcome", required=True,
                    choices=["success", "fail", "partial"])
    sp.add_argument("--feedback", type=float, default=None,
                    help="-1..1 (default: from outcome, labeled defaulted)")
    sp.add_argument("--notes", default="")
    sp.add_argument("--metric", action="append", default=[],
                    help="key=value, repeatable")
    sp.add_argument("--timestamp", default=None, help="ISO timestamp")

    sp = sub.add_parser("feedback", help="rate an experience (latest if no id)")
    sp.add_argument("agent")
    sp.add_argument("--score", type=float, required=True, help="-1..1")
    sp.add_argument("--experience-id", default=None)
    sp.add_argument("--notes", default="")

    sp = sub.add_parser("lessons", help="list lessons; --extract to extract new")
    sp.add_argument("agent")
    sp.add_argument("--extract", action="store_true")
    sp.add_argument("--threshold", type=float, default=-0.3,
                    help="extract at/below this feedback (default -0.3)")

    sp = sub.add_parser("adapt", help="define params/rules and run one "
                                      "bounded adaptation pass")
    sp.add_argument("agent")
    sp.add_argument("--define", action="append", default=[],
                    help="param: name=value:min:max:step[:direction]")
    sp.add_argument("--define-rule", action="append", default=[],
                    help="rule weight: name=weight:min:max:step[:direction]")
    sp.add_argument("--window", type=int, default=20)
    sp.add_argument("--list-only", action="store_true",
                    help="show params + audit, do not adapt")
    sp.add_argument("--no-run", action="store_true",
                    help="only apply --define/--define-rule, do not adapt")

    sp = sub.add_parser("drift", help="recent vs baseline performance trend")
    sp.add_argument("agent")
    sp.add_argument("--window", type=int, default=10)
    sp.add_argument("--threshold", type=float, default=0.2)

    sp = sub.add_parser("report", help="before/after training report")
    sp.add_argument("agent")
    sp.add_argument("--format", choices=["markdown", "json"],
                    default="markdown")
    sp.add_argument("--split-at", default=None, help="ISO timestamp")

    sp = sub.add_parser("curriculum", help="practice tasks: list/add/complete")
    sp.add_argument("agent")
    sp.add_argument("--add", default=None, help="task title to add")
    sp.add_argument("--suite", default="", help="source test/demo suite")
    sp.add_argument("--complete", default=None, help="task id to complete")
    sp.add_argument("--outcome", choices=["success", "fail", "partial"],
                    default="success")
    sp.add_argument("--due-only", action="store_true")
    sp.add_argument("--as-of", default=None, help="ISO timestamp for --due-only")

    sp = sub.add_parser("fleet", help="register agents / fleet status")
    sp.add_argument("--register", default=None, help="agent name to register")
    sp.add_argument("--path", default="", help="path to the agent (with --register)")
    sp.add_argument("--list-only", action="store_true")

    sub.add_parser("demo", help="labeled synthetic multi-agent demo")

    args = p.parse_args(argv)
    home = resolve_home(args.home)
    try:
        if args.cmd == "demo":
            out = run_demo()
        elif args.cmd == "log":
            out = log_experience(home, args.agent, args.task, args.outcome,
                                 feedback=args.feedback, notes=args.notes,
                                 metrics=_parse_metrics(args.metric),
                                 timestamp=args.timestamp)
        elif args.cmd == "feedback":
            out = record_feedback(home, args.agent, args.score,
                                  experience_id=args.experience_id,
                                  notes=args.notes)
        elif args.cmd == "lessons":
            out = (extract_lessons(home, args.agent,
                                   feedback_threshold=args.threshold)
                   if args.extract else
                   {"agent": args.agent,
                    "lessons": read_lessons(home, args.agent)})
        elif args.cmd == "adapt":
            defined = [define_param(home, args.agent, **_parse_define(s, "param"))
                       for s in args.define]
            defined += [define_param(home, args.agent,
                                     **_parse_define(s, "rule"))
                        for s in args.define_rule]
            if args.list_only or args.no_run:
                out = {"agent": args.agent, "defined": defined,
                       "params": read_params(home, args.agent),
                       "audit": read_audit(home, args.agent)}
            else:
                out = adapt(home, args.agent, window=args.window)
                if defined:
                    out["defined"] = defined
        elif args.cmd == "drift":
            out = detect_drift(home, args.agent, window=args.window,
                               threshold=args.threshold)
        elif args.cmd == "report":
            report = training_report(home, args.agent, split_at=args.split_at)
            if args.format == "markdown":
                print(render_markdown(report), end="")
                return 0
            out = report
        elif args.cmd == "curriculum":
            if args.add:
                out = add_task(home, args.agent, args.add, suite=args.suite)
            elif args.complete:
                out = complete_task(home, args.agent, args.complete,
                                    args.outcome)
            elif args.due_only:
                out = {"agent": args.agent,
                       "due": due_tasks(home, args.agent, as_of=args.as_of)}
            else:
                out = {"agent": args.agent,
                       "tasks": read_curriculum(home, args.agent)}
        elif args.cmd == "fleet":
            if args.register:
                out = register_agent(home, args.register, args.path)
            elif args.list_only:
                out = {"agents": read_fleet(home)}
            else:
                out = fleet_status(home)
        else:  # pragma: no cover - argparse restricts choices
            p.error(f"unknown command {args.cmd}")
        print(json.dumps(out, indent=2, default=str))
        return 0
    except (LearnCoreError, ValueError, OSError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
