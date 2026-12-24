"""CLI: python3 -m incident_response <command> ...

JSON on stdout except `report` (Markdown by default). Exit codes: 0 ok
(unavailable metrics / invalid evidence chain reported in-band), 2
usage/input error with a clean `error: ...` on stderr.

DEFENSIVE / AUTHORIZED ONLY: this records incident cases about systems
the operator owns or is authorized to defend. It performs no scanning,
probing, exploitation, credential attacks, retaliation, or any action on
a live system, and sends no communications - the comms log records them.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .cases import (add_case, add_comms, add_timeline_entry,
                    aggregate_metrics, case_summary, create_case, get_case,
                    transition)
from .checklist import DEFAULT_CONTAINMENT_CHECKLIST, run_checklist
from .evidence import add_evidence, verify_chain
from .io_utils import InputError, label, load_store, save_store
from .review import export_lessons, render_case_report, set_review

EXAMPLES = Path(__file__).resolve().parent.parent / "examples"


def _demo() -> dict:
    store = load_store(EXAMPLES / "synthetic_cases.json")
    cases = store["cases"]
    return label(store, {
        "demo": True,
        "cases": [case_summary(c) for c in cases],
        "metrics": aggregate_metrics(cases),
        "evidence_verification": [verify_chain(c) for c in cases],
        "lessons": export_lessons(cases),
    })


def _parse_results(spec: str) -> dict:
    results = {}
    for pair in filter(None, (p.strip() for p in spec.split(","))):
        if "=" not in pair:
            raise InputError(f"--results expects id=result pairs, got {pair!r}")
        key, value = pair.split("=", 1)
        results[key.strip()] = value.strip()
    return results


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(
        prog="incident_response",
        description="Defensive incident-response case management for "
                    "authorized systems only: phases/timeline, hash-"
                    "chained evidence register, containment checklist "
                    "runs, comms log, post-incident review + lessons, "
                    "MTTD/MTTC/MTTR. Records only; acts on nothing.")
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("demo", help="run on the labeled synthetic examples")
    sub.add_parser("checklist-template",
                   help="print the containment checklist template")
    sp = sub.add_parser("init", help="create an empty case file")
    sp.add_argument("file"); sp.add_argument("--synthetic", action="store_true")
    sp.add_argument("--force", action="store_true",
                    help="overwrite an existing file")
    sp = sub.add_parser("create", help="create a case")
    sp.add_argument("file"); sp.add_argument("--id", required=True)
    sp.add_argument("--title", required=True)
    sp.add_argument("--severity", default="medium",
                    choices=["low", "medium", "high", "critical"])
    sp.add_argument("--asset", default=""); sp.add_argument("--owner", default="")
    sp.add_argument("--occurred-at", default=None)
    sp.add_argument("--detected-at", default=None)
    sp = sub.add_parser("list", help="list cases in a file")
    sp.add_argument("file")
    sp = sub.add_parser("show", help="full summary of one case")
    sp.add_argument("file"); sp.add_argument("case_id")
    sp = sub.add_parser("transition", help="advance phase one step")
    sp.add_argument("file"); sp.add_argument("case_id")
    sp.add_argument("phase")
    sp.add_argument("--at", default=None); sp.add_argument("--actor", default="")
    sp.add_argument("--note", default="")
    sp = sub.add_parser("timeline", help="add a timeline entry")
    sp.add_argument("file"); sp.add_argument("case_id")
    sp.add_argument("--at", required=True); sp.add_argument("--note", required=True)
    sp.add_argument("--actor", default=""); sp.add_argument("--phase", default=None)
    sp = sub.add_parser("add-evidence",
                        help="append to the hash-chained evidence register")
    sp.add_argument("file"); sp.add_argument("case_id")
    sp.add_argument("--description", required=True)
    sp.add_argument("--source", default="")
    sp.add_argument("--collected-by", default="")
    sp.add_argument("--at", default=None, help="collected-at ISO timestamp")
    sp.add_argument("--id", default=None, help="evidence id (default EV-<seq>)")
    group = sp.add_mutually_exclusive_group(required=True)
    group.add_argument("--content", help="content to hash (not stored)")
    group.add_argument("--evidence-file", help="file to hash in place")
    group.add_argument("--sha256", help="precomputed content SHA-256 hex")
    sp = sub.add_parser("verify", help="verify evidence hash chain(s)")
    sp.add_argument("file"); sp.add_argument("case_id", nargs="?", default=None)
    sp = sub.add_parser("checklist-run", help="record a containment run")
    sp.add_argument("file"); sp.add_argument("case_id")
    sp.add_argument("--results", required=True,
                    help="id=done|pending|blocked|na,... (unlisted=pending)")
    sp.add_argument("--actor", default=""); sp.add_argument("--at", default=None)
    sp = sub.add_parser("comms", help="append to the comms log (sends nothing)")
    sp.add_argument("file"); sp.add_argument("case_id")
    sp.add_argument("--channel", required=True)
    sp.add_argument("--audience", default="")
    sp.add_argument("--sender", default="")
    sp.add_argument("--summary", required=True)
    sp.add_argument("--at", default=None)
    sp = sub.add_parser("review", help="record the post-incident review")
    sp.add_argument("file"); sp.add_argument("case_id")
    sp.add_argument("--root-cause", default="")
    sp.add_argument("--what-worked", default="")
    sp.add_argument("--what-failed", default="")
    sp.add_argument("--action", action="append", default=[],
                    help="'title|owner|YYYY-MM-DD', repeatable")
    sp.add_argument("--reviewer", default=""); sp.add_argument("--at", default=None)
    sp = sub.add_parser("lessons", help="export lessons (learning-core / "
                                        "project-memory shape)")
    sp.add_argument("file"); sp.add_argument("case_id", nargs="?", default=None)
    sp.add_argument("--format", choices=["lessons", "datapack"],
                    default="lessons")
    sp = sub.add_parser("metrics", help="MTTD/MTTC/MTTR across cases")
    sp.add_argument("file")
    sp = sub.add_parser("report", help="Markdown case report (or JSON)")
    sp.add_argument("file"); sp.add_argument("case_id", nargs="?", default=None)
    sp.add_argument("--format", choices=["markdown", "json"],
                    default="markdown")
    sp.add_argument("--out", default=None, help="write report to this path")

    args = p.parse_args(argv)
    try:
        if args.cmd == "demo":
            out = _demo()
        elif args.cmd == "checklist-template":
            out = {"note": "defensive containment steps for systems you "
                           "control; recording a run performs none of them",
                   "items": DEFAULT_CONTAINMENT_CHECKLIST}
        elif args.cmd == "init":
            if Path(args.file).exists() and not args.force:
                raise InputError(f"{args.file} exists; use --force to overwrite")
            store = {"synthetic": bool(args.synthetic), "cases": []}
            if args.synthetic:
                store["data_label"] = "SYNTHETIC SAMPLE DATA - not real incidents"
            save_store(args.file, store)
            out = {"created": args.file, "synthetic": store["synthetic"],
                   "cases": 0}
        else:
            store = load_store(args.file)
            cases = store["cases"]
            mutate = args.cmd in ("create", "transition", "timeline",
                                  "add-evidence", "checklist-run",
                                  "comms", "review")
            if args.cmd == "create":
                out = {"created": add_case(store, create_case(
                    args.id, args.title, severity=args.severity,
                    asset=args.asset, owner=args.owner,
                    occurred_at=args.occurred_at,
                    detected_at=args.detected_at))}
            elif args.cmd == "list":
                out = {"case_count": len(cases),
                       "cases": [{"id": c.get("id"), "title": c.get("title"),
                                  "severity": c.get("severity"),
                                  "phase": c.get("phase")} for c in cases]}
            elif args.cmd == "show":
                out = case_summary(get_case(store, args.case_id))
            elif args.cmd == "transition":
                case = transition(get_case(store, args.case_id), args.phase,
                                  timestamp=args.at, actor=args.actor,
                                  note=args.note)
                out = {"id": case["id"], "phase": case["phase"]}
            elif args.cmd == "timeline":
                out = {"entry": add_timeline_entry(
                    get_case(store, args.case_id), args.at, args.note,
                    actor=args.actor, phase=args.phase)}
            elif args.cmd == "add-evidence":
                out = {"evidence": add_evidence(
                    get_case(store, args.case_id), args.description,
                    source=args.source, collected_by=args.collected_by,
                    collected_at=args.at, content=args.content,
                    file_path=args.evidence_file,
                    content_sha256=args.sha256, evidence_id=args.id)}
            elif args.cmd == "verify":
                selected = ([get_case(store, args.case_id)]
                            if args.case_id else cases)
                results = [verify_chain(c) for c in selected]
                out = {"all_valid": all(r["valid"] for r in results),
                       "cases": results}
            elif args.cmd == "checklist-run":
                out = {"run": run_checklist(
                    get_case(store, args.case_id),
                    _parse_results(args.results),
                    actor=args.actor, at=args.at)}
            elif args.cmd == "comms":
                out = {"comms_entry": add_comms(
                    get_case(store, args.case_id), args.channel,
                    args.audience, args.summary, sender=args.sender,
                    at=args.at)}
            elif args.cmd == "review":
                out = {"review": set_review(
                    get_case(store, args.case_id),
                    root_cause=args.root_cause,
                    what_worked=args.what_worked,
                    what_failed=args.what_failed,
                    action_items=args.action, reviewed_at=args.at,
                    reviewer=args.reviewer)}
            elif args.cmd == "lessons":
                selected = ([get_case(store, args.case_id)]
                            if args.case_id else cases)
                out = export_lessons(selected, fmt=args.format)
            elif args.cmd == "metrics":
                out = aggregate_metrics(cases)
            elif args.cmd == "report":
                if args.case_id:
                    selected = [get_case(store, args.case_id)]
                elif len(cases) == 1:
                    selected = cases
                elif not cases:
                    raise InputError("no cases in file; nothing to report")
                else:
                    raise InputError("multiple cases in file; name a case_id")
                if args.format == "json":
                    out = case_summary(selected[0])
                else:
                    text = render_case_report(
                        selected[0],
                        synthetic=bool(store.get("synthetic")))
                    if args.out:
                        Path(args.out).write_text(text, encoding="utf-8")
                        out = {"written": args.out, "bytes": len(text)}
                    else:
                        print(text, end="")
                        return 0
            else:  # pragma: no cover - argparse restricts choices
                p.error(f"unknown command {args.cmd}")
            if mutate:
                save_store(args.file, store)
            out = label(store, out)
        print(json.dumps(out, indent=2, default=str))
        return 0
    except (InputError, ValueError, OSError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
