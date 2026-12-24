"""CLI: python3 -m adversary_library <command> ...

JSON on stdout, except `report` (Markdown by default). Exit codes:
0 ok (unavailable items reported in-band), 2 usage/input error with a
clean `error: ...` on stderr. Planning only; no execution capability.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .catalog import (CatalogError, append_scenario, load_library,
                      search_scenarios)
from .relevance import (RelevanceError, build_pack, coverage_gaps,
                        load_detected, load_profile, score_relevance)
from .report import analyze, render_markdown
from .safety import BOUNDARY, SafetyError

EXAMPLES = Path(__file__).resolve().parent.parent / "examples"


def _library(args):
    return load_library(getattr(args, "library", None),
                        include_seeds=not getattr(args, "no_seeds", False))


def _profile(args):
    path = getattr(args, "profile", None)
    return load_profile(path) if path else None


def _detected(args):
    path, inline = getattr(args, "detected", None), \
        getattr(args, "detected_list", None)
    if not path and not inline:
        return None, False, []
    return load_detected(path=path, inline=inline)


def _demo():
    lib = load_library(EXAMPLES / "synthetic_library.json")
    profile = load_profile(EXAMPLES / "synthetic_stack_profile.json")
    detected, synth, invalid = load_detected(
        path=EXAMPLES / "synthetic_detected.json")
    result = analyze(lib, profile=profile, detected=detected,
                     detected_synthetic=synth, invalid_detected=invalid)
    pack = build_pack(lib["scenarios"], profile=profile, top=5)
    return {"demo": True,
            "data_note": "Seed catalog is planning knowledge; the stack "
                         "profile, detected list, and extra library "
                         "scenario are SYNTHETIC sample data.",
            **result, "example_pack_top5": pack}


def main(argv=None) -> int:
    p = argparse.ArgumentParser(
        prog="adversary_library",
        description="ATT&CK-mapped adversary-emulation PLANNING library "
                    "(defensive/authorized-only; no exploitation "
                    "instructions, no execution capability).")
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("demo", help="seed catalog + labeled synthetic profile")

    def add(name, help_text, profile=False, detected=False):
        sp = sub.add_parser(name, help=help_text)
        sp.add_argument("--library", default=None,
                        help="operator scenario library JSON (merged "
                             "with built-in seeds)")
        sp.add_argument("--no-seeds", action="store_true",
                        help="operator library only, no built-in seeds")
        if profile:
            sp.add_argument("--profile", default=None,
                            help="supplied stack profile JSON "
                                 "(platform -> weight 0..1)")
        if detected:
            sp.add_argument("--detected", default=None,
                            help="supplied detected-technique list file")
            sp.add_argument("--detected-list", default=None,
                            help="comma list, e.g. T1059.001,T1078")
        return sp

    sp = add("list", "list/search scenarios")
    sp.add_argument("--query", default=None)
    sp.add_argument("--tactic", default=None)
    sp.add_argument("--platform", default=None)
    sp.add_argument("--technique", default=None)
    add("relevance", "relevance vs supplied stack profile", profile=True)
    sp = add("pack", "build a detection-validation plan pack (JSON)",
             profile=True)
    sp.add_argument("--top", type=int, default=None)
    sp.add_argument("--tactic", default=None)
    sp.add_argument("--platform", default=None)
    sp.add_argument("--ids", default=None,
                    help="comma list of scenario ids, e.g. ADV-001,ADV-004")
    sp.add_argument("--min-relevance", type=float, default=None)
    sp.add_argument("--out", default=None, help="write pack JSON to file")
    add("gaps", "coverage gaps vs supplied detected list", detected=True)
    add("analyze", "catalog + relevance + gaps, JSON",
        profile=True, detected=True)
    sp = add("report", "Markdown catalog report (or --format json)",
             profile=True, detected=True)
    sp.add_argument("--format", choices=["markdown", "json"],
                    default="markdown")
    sp.add_argument("--out", default=None)

    sp = sub.add_parser("add-scenario",
                        help="append an operator scenario (planning "
                             "fields only; payload/secret fields refused)")
    sp.add_argument("--library", required=True)
    sp.add_argument("--id", required=True, dest="scenario_id")
    sp.add_argument("--name", required=True)
    sp.add_argument("--technique", required=True, dest="technique_id")
    sp.add_argument("--technique-name", default=None)
    sp.add_argument("--tactic", default=None)
    sp.add_argument("--platforms", default=None,
                    help="comma list, e.g. windows,cloud")
    sp.add_argument("--prerequisites", default=None,
                    help="semicolon-separated planning prerequisites")
    sp.add_argument("--expected-detections", default=None,
                    help="semicolon-separated expected detections")
    sp.add_argument("--safety-notes", default=None)

    args = p.parse_args(argv)
    try:
        if args.cmd == "demo":
            print(json.dumps(_demo(), indent=2, default=str))
        elif args.cmd == "add-scenario":
            record = {
                "scenario_id": args.scenario_id, "name": args.name,
                "technique_id": args.technique_id,
                "technique_name": args.technique_name,
                "tactic": args.tactic,
                "platforms": args.platforms,
                "prerequisites": (args.prerequisites.split(";")
                                  if args.prerequisites else None),
                "expected_detections": (
                    args.expected_detections.split(";")
                    if args.expected_detections else None),
                "safety_notes": args.safety_notes,
            }
            print(json.dumps(append_scenario(args.library, record),
                             indent=2, default=str))
        elif args.cmd == "list":
            lib = _library(args)
            found = search_scenarios(lib["scenarios"], query=args.query,
                                     tactic=args.tactic,
                                     platform=args.platform,
                                     technique=args.technique)
            print(json.dumps({"boundary": BOUNDARY,
                              "data_label": lib["data_label"],
                              "coverage": lib["coverage"],
                              "invalid": lib["invalid"],
                              "matched": len(found),
                              "scenarios": found},
                             indent=2, default=str))
        elif args.cmd == "relevance":
            lib = _library(args)
            print(json.dumps({"data_label": lib["data_label"],
                              **score_relevance(lib["scenarios"],
                                                _profile(args))},
                             indent=2, default=str))
        elif args.cmd == "pack":
            lib = _library(args)
            pack = build_pack(
                lib["scenarios"], profile=_profile(args), top=args.top,
                tactic=args.tactic, platform=args.platform,
                scenario_ids=(args.ids.split(",") if args.ids else None),
                min_relevance=args.min_relevance)
            text = json.dumps(pack, indent=2, default=str)
            if args.out:
                Path(args.out).write_text(text + "\n", encoding="utf-8")
                print(json.dumps({"written": args.out,
                                  "case_count": pack["case_count"],
                                  "techniques": pack["techniques"]}))
            else:
                print(text)
        elif args.cmd == "gaps":
            lib = _library(args)
            detected, synth, invalid = _detected(args)
            print(json.dumps({"data_label": lib["data_label"],
                              **coverage_gaps(
                                  lib["scenarios"], detected=detected,
                                  detected_synthetic=synth,
                                  invalid_detected=invalid)},
                             indent=2, default=str))
        else:
            lib = _library(args)
            detected, synth, invalid = _detected(args)
            result = analyze(lib, profile=_profile(args),
                             detected=detected, detected_synthetic=synth,
                             invalid_detected=invalid)
            if args.cmd == "analyze":
                print(json.dumps(result, indent=2, default=str))
            elif args.cmd == "report":
                text = (json.dumps(result, indent=2, default=str)
                        if args.format == "json"
                        else render_markdown(result))
                if args.out:
                    Path(args.out).write_text(text + "\n", encoding="utf-8")
                    print(json.dumps({"written": args.out,
                                      "format": args.format,
                                      "data_label": result["data_label"]}))
                else:
                    print(text)
    except (CatalogError, RelevanceError, SafetyError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    return 0
