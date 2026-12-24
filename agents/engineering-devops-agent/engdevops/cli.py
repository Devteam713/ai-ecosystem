"""CLI: python3 -m engdevops <demo|scan|audit|oncall|checklist|add|list|
postmortem|report>

JSON on stdout except `report`/`postmortem` (Markdown by default).
Exit 0 ok (NO-GO gate and heuristic findings are reported, not errors),
2 usage/input error. Executes NO infrastructure changes: scan/audit are
read-only; checklist records operator-reported pass/fail only.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .core import (DEFAULT_DEPLOY_STEPS, EngError, add_debt, add_incident,
                   audit_manifest, debt_ranking, empty_store, load_store,
                   oncall_rotation, postmortem, run_checklist, save_store,
                   scan_repo)
from .report import build_report, render_markdown

EXAMPLES = Path(__file__).resolve().parent.parent / "examples"
DEFAULT_STORE = "engdevops-store.json"


def _csv_list(value):
    return [x.strip() for x in (value or "").split(",") if x.strip()]


def _demo(real_dir=None) -> dict:
    store = load_store(EXAMPLES / "synthetic_store.json")
    sample_repo = EXAMPLES / "synthetic_sample_repo"
    out = {
        "demo": True,
        "data_label": "SYNTHETIC SAMPLE DATA - generated example repo/store, "
                      "not Erik's or any real system's records",
        "safety": "read-only scan of the bundled synthetic sample repo; "
                  "no infrastructure changes executed",
        "repo_scan": scan_repo(sample_repo),
        "dependency_audits": [
            audit_manifest(sample_repo / "requirements.txt"),
            audit_manifest(sample_repo / "package.json")],
        "tech_debt": debt_ranking(store),
        "incidents": store["incidents"],
        "postmortem_example": postmortem(store, store["incidents"][0]["id"])["markdown"]
        if store["incidents"] else None,
        "checklist_example": run_checklist(
            passed=["tests_pass", "backup", "rollback_plan", "env_vars"],
            label="synthetic demo run (not a real deploy)"),
        "oncall_example": oncall_rotation(
            ["ana", "ben", "cy"], "2027-01-04", weeks=6),
    }
    if real_dir:
        out["real_dir_scan_read_only"] = {
            "label": "REAL directory scanned read-only at operator request; "
                     "counts describe that directory only",
            **scan_repo(real_dir)}
    return out


def main(argv=None) -> int:
    p = argparse.ArgumentParser(
        prog="engdevops",
        description="Repo health, incidents, checklists, tech debt, "
                    "dependency audit (heuristic), on-call. No infra changes.")
    sub = p.add_subparsers(dest="cmd", required=True)
    sp = sub.add_parser("demo", help="run on labeled synthetic sample data")
    sp.add_argument("--real-dir", default=None,
                    help="also scan this real directory read-only (labeled)")
    sp = sub.add_parser("scan", help="read-only repo health scan of a local dir")
    sp.add_argument("dir")
    sp = sub.add_parser("audit", help="heuristic dependency audit of a manifest")
    sp.add_argument("manifest", help="requirements.txt or package.json")
    sp = sub.add_parser("oncall", help="fair on-call rotation schedule")
    sp.add_argument("--members", required=True, help="comma-separated names")
    sp.add_argument("--start", required=True, help="ISO date YYYY-MM-DD")
    sp.add_argument("--weeks", type=int, default=4)
    sp.add_argument("--shift-days", type=int, default=7)
    sp.add_argument("--unavailable", default=None,
                    help="e.g. ana:2027-01-11,ben:2027-01-18")
    sp = sub.add_parser("checklist", help="deploy checklist gate (records only)")
    sp.add_argument("--pass", dest="passed", default="",
                    help=f"comma-separated passed steps; known: "
                         f"{','.join(s[0] for s in DEFAULT_DEPLOY_STEPS)}")
    sp.add_argument("--fail", dest="failed", default="")
    sp.add_argument("--label", default=None)
    sp.add_argument("--store", default=None,
                    help="also record the run in this JSON store")
    sp = sub.add_parser("add", help="add incident|debt")
    sp.add_argument("kind", choices=["incident", "debt"])
    sp.add_argument("--store", default=DEFAULT_STORE)
    sp.add_argument("--title", default=None)
    sp.add_argument("--severity", default=None,
                    help="incident: sev1..sev4; debt: 1..5")
    sp.add_argument("--status", default="open")
    sp.add_argument("--summary", default=None)
    sp.add_argument("--root-cause", default=None)
    sp.add_argument("--timeline", action="append", default=[],
                    help="'HH:MM event' (repeatable)")
    sp.add_argument("--action", action="append", default=[],
                    help="action item (repeatable)")
    sp.add_argument("--effort", type=float, default=None,
                    help="debt effort, person-days")
    sp.add_argument("--area", default=None)
    sp.add_argument("--notes", default=None)
    for name in ("list", "report"):
        sp = sub.add_parser(name)
        sp.add_argument("--store", default=DEFAULT_STORE)
        if name == "report":
            sp.add_argument("--scan", default=None, help="also scan this dir")
            sp.add_argument("--manifest", action="append", default=[])
            sp.add_argument("--format", choices=["markdown", "json"],
                            default="markdown")
            sp.add_argument("--out", default=None)
    sp = sub.add_parser("postmortem", help="postmortem template from an incident")
    sp.add_argument("incident_id")
    sp.add_argument("--store", default=DEFAULT_STORE)
    sp.add_argument("--format", choices=["markdown", "json"], default="markdown")

    args = p.parse_args(argv)
    try:
        if args.cmd == "demo":
            print(json.dumps(_demo(args.real_dir), indent=2, default=str))
        elif args.cmd == "scan":
            print(json.dumps(scan_repo(args.dir), indent=2, default=str))
        elif args.cmd == "audit":
            print(json.dumps(audit_manifest(args.manifest), indent=2))
        elif args.cmd == "oncall":
            unavail = {}
            for part in _csv_list(args.unavailable):
                if ":" not in part:
                    raise EngError(f"--unavailable entry {part!r} must be name:YYYY-MM-DD")
                name, day = part.split(":", 1)
                unavail.setdefault(name.strip(), []).append(day.strip())
            print(json.dumps(oncall_rotation(
                _csv_list(args.members), args.start, args.weeks,
                shift_days=args.shift_days, unavailable=unavail), indent=2))
        elif args.cmd == "checklist":
            store = None
            if args.store:
                store = (load_store(args.store) if Path(args.store).exists()
                         else empty_store())
            run = run_checklist(passed=_csv_list(args.passed),
                                failed=_csv_list(args.failed),
                                store=store, label=args.label)
            if store is not None:
                save_store(args.store, store)
            print(json.dumps(run, indent=2))
        elif args.cmd == "add":
            store = (load_store(args.store) if Path(args.store).exists()
                     else empty_store())
            if args.kind == "incident":
                out = add_incident(store, args.title,
                                   severity=args.severity or "sev3",
                                   status=args.status, summary=args.summary,
                                   timeline=args.timeline,
                                   root_cause=args.root_cause,
                                   action_items=args.action)
            else:
                if args.severity is None or args.effort is None:
                    raise EngError("debt needs --severity 1..5 and --effort person-days")
                out = add_debt(store, args.title, float(args.severity),
                               args.effort, area=args.area, notes=args.notes)
            save_store(args.store, store)
            print(json.dumps({"added": out, "store": args.store}, indent=2))
        elif args.cmd == "list":
            print(json.dumps(load_store(args.store), indent=2, default=str))
        elif args.cmd == "postmortem":
            pm = postmortem(load_store(args.store), args.incident_id)
            print(json.dumps(pm, indent=2, default=str)
                  if args.format == "json" else pm["markdown"],
                  end="" if args.format != "json" else "\n")
        elif args.cmd == "report":
            store = load_store(args.store)
            report = build_report(
                store,
                scan=scan_repo(args.scan) if args.scan else None,
                audits=[audit_manifest(m) for m in args.manifest])
            text = (json.dumps(report, indent=2, default=str)
                    if args.format == "json" else render_markdown(report))
            if args.out:
                Path(args.out).write_text(text, encoding="utf-8")
                print(json.dumps({"written": args.out, "format": args.format}))
            else:
                print(text, end="" if text.endswith("\n") else "\n")
        return 0
    except (EngError, ValueError, OSError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
