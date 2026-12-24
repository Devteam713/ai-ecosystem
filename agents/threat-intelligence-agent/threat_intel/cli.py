"""CLI: python3 -m threat_intel <command> ...

JSON on stdout, except `draft`/`report` (Markdown by default; the
draft is approval-gated and never sent). Exit codes: 0 ok
(unavailable items are reported in-band, not errors), 2 usage /
input error with a clean `error: ...` on stderr.

Defensive, authorized-target only: every command analyzes files the
operator supplies. Nothing here fetches a feed or contacts an
indicator. Indicators are defanged in all output.
"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import date
from pathlib import Path

from .ingest import IngestError, load_intel
from .relevance import load_profile, normalize_profile
from .report import analyze, render_draft

EXAMPLES = Path(__file__).resolve().parent.parent / "examples"
DEMO_AS_OF = date(2026, 12, 24)  # fixed so the synthetic demo is stable


def _profile_from_args(args):
    if getattr(args, "profile", None):
        return load_profile(args.profile)
    if any(getattr(args, k, None) for k in ("sector", "stack", "keywords")):
        return normalize_profile({
            "sector": args.sector, "stack": args.stack,
            "keywords": args.keywords})
    return None


def _load(args):
    ds = load_intel(args.file, map_override=getattr(args, "map", None))
    as_of = (date.fromisoformat(args.as_of)
             if getattr(args, "as_of", None) else None)
    return analyze(ds, profile=_profile_from_args(args), as_of=as_of)


def _demo() -> dict:
    ds = load_intel(EXAMPLES / "synthetic_intel.json")
    profile = load_profile(EXAMPLES / "synthetic_profile.json")
    result = analyze(ds, profile=profile, as_of=DEMO_AS_OF)
    return {
        "demo": True,
        "data_label": result["data_label"],
        "boundary": result["boundary"],
        "as_of": DEMO_AS_OF.isoformat(),
        "coverage": result["coverage"],
        "intake": result["intake"],
        "lifecycle_counts": result["lifecycle"]["counts"],
        "actionable_active": result["lifecycle"]["actionable_active"],
        "excluded_from_action": result["lifecycle"]["excluded_from_action"],
        "relevance": result["relevance"],
    }


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(
        prog="threat_intel",
        description="Defensive threat-intel register management over "
                    "supplied files (authorized targets only; no feed "
                    "fetching, indicators defanged, drafts never sent).")
    sub = p.add_subparsers(dest="cmd", required=True)

    sub.add_parser("demo", help="labeled synthetic sample, end to end")

    def add(name, help_text, profile=False, as_of=False):
        sp = sub.add_parser(name, help=help_text)
        sp.add_argument("file", help="intel register JSON/CSV (supplied)")
        sp.add_argument("--map", default=None,
                        help="explicit mapping, e.g. indicator_value=ioc")
        if as_of:
            sp.add_argument("--as-of", default=None,
                            help="YYYY-MM-DD (default: today)")
        if profile:
            sp.add_argument("--profile", default=None,
                            help="supplied asset profile JSON")
            sp.add_argument("--sector", default=None)
            sp.add_argument("--stack", default=None,
                            help="comma-separated stack keywords")
            sp.add_argument("--keywords", default=None,
                            help="comma-separated keywords")
        return sp

    add("intake", "coverage + deduped register (defanged)", as_of=True)
    add("lifecycle", "active/expired/revoked + expiry flags", as_of=True)
    add("relevance", "relevance vs supplied asset profile",
        profile=True, as_of=True)
    add("analyze", "everything, JSON", profile=True, as_of=True)
    sp = add("draft", "approval-gated Markdown intel draft (never sent)",
             profile=True, as_of=True)
    sp.add_argument("--title", default=None)
    sp.add_argument("--out", default=None, help="write draft to this file")
    sp = add("report", "Markdown draft (or --format json)",
             profile=True, as_of=True)
    sp.add_argument("--format", choices=["markdown", "json"],
                    default="markdown")
    sp.add_argument("--title", default=None)
    sp.add_argument("--out", default=None, help="write report to this file")

    args = p.parse_args(argv)
    try:
        if args.cmd == "demo":
            print(json.dumps(_demo(), indent=2, default=str))
            return 0
        result = _load(args)
        if args.cmd == "intake":
            out = {k: result[k] for k in
                   ("boundary", "data_label", "as_of", "coverage",
                    "intake", "register")}
            print(json.dumps(out, indent=2, default=str))
        elif args.cmd == "lifecycle":
            print(json.dumps({"data_label": result["data_label"],
                              **result["lifecycle"]},
                             indent=2, default=str))
        elif args.cmd == "relevance":
            print(json.dumps({"data_label": result["data_label"],
                              "relevance": result["relevance"]},
                             indent=2, default=str))
        elif args.cmd == "analyze":
            print(json.dumps(result, indent=2, default=str))
        elif args.cmd in ("draft", "report"):
            if args.cmd == "report" and args.format == "json":
                text = json.dumps(result, indent=2, default=str)
            else:
                text = render_draft(result, title=args.title)
            if args.out:
                Path(args.out).write_text(text + "\n", encoding="utf-8")
                print(json.dumps({
                    "written": args.out,
                    "data_label": result["data_label"],
                    "approval_gated": True,
                    "note": "draft written locally only; not sent -- "
                            "Erik approves exact text before sharing"}))
            else:
                print(text)
    except (IngestError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    return 0
