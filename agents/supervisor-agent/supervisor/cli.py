"""CLI: python3 -m supervisor <command> [--workspace DIR] [--state FILE]

JSON on stdout, except `report` (Markdown by default). Exit codes:
0 ok (warnings/escalations are reported in-band, not errors),
2 usage/input error with a clean `error: ...` on stderr.
Agent dirs are read-only; the only write is the supervisor state file
(queue + recorded runs) and an explicit report --out.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .escalation import evaluate_escalations
from .health import health_report
from .registry import scan_workspace
from .report import daily_report, render_markdown
from .state import DEFAULT_STATE, PRIORITIES, STATUSES, State

EXAMPLES = Path(__file__).resolve().parent.parent / "examples"
DEFAULT_WORKSPACE = str(Path.home() / "workspace")


def _demo(workspace: str, synthetic: bool) -> dict:
    if synthetic:
        ws = EXAMPLES / "synthetic-workspace"
        label = ("SYNTHETIC SAMPLE WORKSPACE - bundled example agent "
                 "dirs, not Erik's real agents")
    else:
        ws, label = Path(workspace), None
    rep = daily_report(ws, state=None, data_label=label)
    return {"demo": True, "synthetic": synthetic,
            "data_label": rep["data_label"], "date": rep["date"],
            "workspace": rep["workspace"],
            "registry_summary": rep["registry_summary"],
            "health_summary": rep["health_summary"],
            "missing_tests": rep["missing_tests"],
            "missing_readme": rep["missing_readme"],
            "missing_zip": rep["missing_zip"],
            "escalations": rep["escalations"],
            "agents": [{"name": a["name"],
                        "test_file_count": a["test_file_count"],
                        "has_readme": a["has_readme"],
                        "zip_available": a["zip"]["available"],
                        "last_modified": a["last_modified"]}
                       for a in rep["agents"]]}


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(
        prog="supervisor",
        description="Oversees Erik's local agents: registry, health, "
                    "queue, escalations, daily report. Read-only scan; "
                    "no auto-fix/deploy without approval.")
    p.add_argument("--workspace", default=DEFAULT_WORKSPACE,
                   help="workspace to scan (default ~/workspace)")
    p.add_argument("--state", default=DEFAULT_STATE,
                   help="supervisor state file (queue + recorded runs)")
    p.add_argument("--zip-dir", default=None,
                   help="where <agent>.zip files live "
                        "(default <workspace>/your_files)")
    sub = p.add_subparsers(dest="cmd", required=True)

    sub.add_parser("scan", help="registry scan (read-only)")
    sub.add_parser("registry", help="alias for scan")
    sp = sub.add_parser("health", help="health checks per agent")
    sp.add_argument("--agent", default=None, help="only this agent")
    sp.add_argument("--stale-days", type=int, default=30)
    sp.add_argument("--run-tests", action="store_true",
                    help="EXECUTE each agent's unittest suite "
                         "(explicit opt-in; records runs in state)")
    sp.add_argument("--timeout", type=int, default=120,
                    help="per-agent test timeout seconds")
    sp = sub.add_parser("queue", help="task queue")
    q = sp.add_subparsers(dest="qcmd", required=True)
    qa = q.add_parser("add")
    qa.add_argument("title")
    qa.add_argument("--assignee", default=None)
    qa.add_argument("--priority", choices=PRIORITIES, default="normal")
    qa.add_argument("--due", default=None, help="ISO 8601 date/datetime")
    ql = q.add_parser("list")
    ql.add_argument("--status", choices=STATUSES, default=None)
    ql.add_argument("--assignee", default=None)
    qs = q.add_parser("assign")
    qs.add_argument("task_id"); qs.add_argument("agent")
    qt = q.add_parser("status")
    qt.add_argument("task_id"); qt.add_argument("status", choices=STATUSES)
    sp = sub.add_parser("escalations", help="escalation rules only")
    sp.add_argument("--stale-days", type=int, default=30)
    sp = sub.add_parser("report", help="daily supervisor report")
    sp.add_argument("--format", choices=["markdown", "json"],
                    default="markdown")
    sp.add_argument("--out", default=None)
    sp.add_argument("--stale-days", type=int, default=30)
    sp.add_argument("--run-tests", action="store_true",
                    help="EXECUTE test suites (explicit opt-in)")
    sp = sub.add_parser("demo", help="scan Erik's actual workspace "
                                     "(read-only); --synthetic for the "
                                     "bundled labeled sample")
    sp.add_argument("--synthetic", action="store_true")

    args = p.parse_args(argv)
    try:
        if args.cmd == "demo":
            out = _demo(args.workspace, args.synthetic)
        elif args.cmd in ("scan", "registry"):
            st = State(args.state)
            out = scan_workspace(args.workspace, zip_dir=args.zip_dir,
                                 runs=st.runs)
        elif args.cmd == "health":
            st = State(args.state)
            out = health_report(args.workspace, zip_dir=args.zip_dir,
                                stale_days=args.stale_days,
                                run_tests=args.run_tests, only=args.agent,
                                timeout=args.timeout, runs=st.runs)
            if args.run_tests:
                for r in out["results"]:
                    if r["tests_run"] is not None:
                        st.record_run(r["name"],
                                      {"tests": r["tests_run"]})
        elif args.cmd == "queue":
            st = State(args.state)
            if args.qcmd == "add":
                if args.assignee:
                    names = {a["name"] for a in
                             scan_workspace(args.workspace)["agents"]}
                    if args.assignee not in names:
                        raise ValueError(
                            f"assignee {args.assignee!r} is not a "
                            f"discovered agent in {args.workspace}")
                out = st.add_task(args.title, assignee=args.assignee,
                                  priority=args.priority, due=args.due)
            elif args.qcmd == "list":
                out = {"summary": st.queue_summary(),
                       "tasks": st.list_tasks(status=args.status,
                                              assignee=args.assignee)}
            elif args.qcmd == "assign":
                names = {a["name"] for a in
                         scan_workspace(args.workspace)["agents"]}
                if args.agent not in names:
                    raise ValueError(
                        f"agent {args.agent!r} is not a discovered "
                        f"agent in {args.workspace}")
                out = st.assign(args.task_id, args.agent)
            else:
                out = st.set_status(args.task_id, args.status)
        elif args.cmd == "escalations":
            st = State(args.state)
            health = health_report(args.workspace, zip_dir=args.zip_dir,
                                   stale_days=args.stale_days, runs=st.runs)
            out = {"escalations": evaluate_escalations(health, st.tasks),
                   "note": "Erik approval required; no auto-fix/deploy"}
        elif args.cmd == "report":
            st = State(args.state)
            rep = daily_report(args.workspace, state=st,
                               zip_dir=args.zip_dir,
                               stale_days=args.stale_days,
                               run_tests=args.run_tests)
            text = (json.dumps(rep, indent=2, default=str)
                    if args.format == "json" else render_markdown(rep))
            if args.out:
                Path(args.out).write_text(text, encoding="utf-8")
                print(json.dumps({"written": args.out,
                                  "format": args.format}))
            else:
                print(text)
            return 0
        else:  # pragma: no cover - argparse restricts choices
            p.error(f"unknown command {args.cmd}")
        print(json.dumps(out, indent=2, default=str))
        return 0
    except (ValueError, OSError, json.JSONDecodeError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
