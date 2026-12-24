"""CLI: python3 -m redteam_planner <command> ...

JSON on stdout, except `report` (Markdown by default). Exit codes:
0 ok (unavailable/blocked items are reported in-band for read commands),
2 usage/input error -- and for `approve`, a refused approval -- with a
clean message. `approve` writes the updated engagement file ONLY when
the gate passes; a blocked approval writes nothing.

Defensive/authorized-only, planning only: every command reads an
engagement file the operator supplies. Nothing here scans, probes,
executes, or touches a network.
"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import date
from pathlib import Path

from .catalog import list_catalog
from .engagement import EngagementError, load_engagement, register
from .gate import evaluate_gate
from .report import analyze, render_markdown
from .roe import check_roe, roe_template
from .timeline import check_timeline

EXAMPLES = Path(__file__).resolve().parent.parent / "examples"
DEMO_AS_OF = date(2026, 12, 24)  # fixed so the synthetic demo is stable


def _as_of(args):
    return date.fromisoformat(args.as_of) if getattr(args, "as_of", None) \
        else None


def _demo() -> dict:
    blocked = analyze(load_engagement(
        EXAMPLES / "synthetic_engagement_blocked.json"), as_of=DEMO_AS_OF)
    ready = analyze(load_engagement(
        EXAMPLES / "synthetic_engagement_ready.json"), as_of=DEMO_AS_OF)
    return {
        "demo": True,
        "data_label": blocked["data_label"],
        "boundary": blocked["boundary"],
        "as_of": DEMO_AS_OF.isoformat(),
        "blocked_example_gate": blocked["gate"],
        "blocked_example_register": {
            k: blocked["register"][k] for k in
            ("targets_total", "authorized", "not_authorized",
             "all_authorized")},
        "ready_example_gate": ready["gate"],
        "ready_example_coverage_by_tactic":
            ready["technique_selections"]["coverage_by_tactic"],
        "ready_example_timeline": {
            k: ready["timeline"][k] for k in
            ("entries_total", "deconfliction_entries",
             "planned_outside_windows")},
        "catalog": {"catalog_size": list_catalog()["catalog_size"]},
    }


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(
        prog="redteam_planner",
        description="Adversary-emulation PLANNING + detection validation "
                    "(defensive/authorized-only; no execution, no "
                    "scanning, no network).")
    sub = p.add_subparsers(dest="cmd", required=True)

    sub.add_parser("demo", help="labeled synthetic sample, end to end")
    sp = sub.add_parser("techniques", help="built-in ATT&CK catalog "
                                           "(IDs/names/tactics only)")
    sp.add_argument("--tactic", default=None)
    sub.add_parser("roe-template", help="blank RoE skeleton + checklists")

    def add(name, help_text):
        sp = sub.add_parser(name, help=help_text)
        sp.add_argument("file", help="engagement JSON (operator-supplied)")
        sp.add_argument("--as-of", default=None,
                        help="YYYY-MM-DD (default: today)")
        return sp

    add("register", "authorized-targets register verdicts")
    add("roe-check", "rules-of-engagement completeness")
    add("gate", "approval-gate verdict with named blockers")
    add("timeline", "timeline / deconfliction log checks")
    add("analyze", "everything, JSON")
    sp = add("report", "Markdown report (or --format json)")
    sp.add_argument("--format", choices=["markdown", "json"],
                    default="markdown")
    sp.add_argument("--out", default=None, help="write report to this file")
    sp = add("approve", "move to 'approved' IF the gate passes "
                        "(writes --out; refuses otherwise)")
    sp.add_argument("--approver", required=True,
                    help="named approver (recorded in the output file)")
    sp.add_argument("--out", required=True,
                    help="where to write the approved engagement JSON")

    args = p.parse_args(argv)
    try:
        if args.cmd == "demo":
            print(json.dumps(_demo(), indent=2, default=str))
        elif args.cmd == "techniques":
            print(json.dumps(list_catalog(args.tactic), indent=2))
        elif args.cmd == "roe-template":
            print(json.dumps(roe_template(), indent=2))
        elif args.cmd == "approve":
            data = load_engagement(args.file)
            parts = evaluate_gate(data, _as_of(args),
                                  approver_override=args.approver)
            gate = parts["gate"]
            if not gate["approvable"]:
                print(json.dumps({"approved": False,
                                  "written": None, **gate},
                                 indent=2, default=str))
                print("error: approval refused -- gate blockers above; "
                      "nothing written", file=sys.stderr)
                return 2
            out_data = {k: v for k, v in data.items()
                        if not k.startswith("_")}
            eng = dict(out_data.get("engagement") or {})
            eng.update({"status": "approved", "approver": args.approver,
                        "approved_as_of": gate["as_of"]})
            out_data["engagement"] = eng
            Path(args.out).write_text(
                json.dumps(out_data, indent=2) + "\n", encoding="utf-8")
            print(json.dumps({"approved": True, "written": args.out,
                              **gate}, indent=2, default=str))
        else:
            data = load_engagement(args.file)
            as_of = _as_of(args)
            if args.cmd == "register":
                print(json.dumps({"data_label": analyze(data, as_of)
                                  ["data_label"],
                                  **register(data, as_of)},
                                 indent=2, default=str))
            elif args.cmd == "roe-check":
                print(json.dumps(check_roe(data.get("roe")),
                                 indent=2, default=str))
            elif args.cmd == "gate":
                print(json.dumps(evaluate_gate(data, as_of)["gate"],
                                 indent=2, default=str))
            elif args.cmd == "timeline":
                roe = check_roe(data.get("roe"))
                print(json.dumps(check_timeline(data.get("timeline"),
                                                roe["windows"]),
                                 indent=2, default=str))
            elif args.cmd == "analyze":
                print(json.dumps(analyze(data, as_of), indent=2,
                                 default=str))
            elif args.cmd == "report":
                result = analyze(data, as_of)
                text = (json.dumps(result, indent=2, default=str)
                        if args.format == "json"
                        else render_markdown(result))
                if args.out:
                    Path(args.out).write_text(text + "\n",
                                              encoding="utf-8")
                    print(json.dumps({"written": args.out,
                                      "format": args.format,
                                      "data_label": result["data_label"]}))
                else:
                    print(text)
    except (EngagementError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    return 0
