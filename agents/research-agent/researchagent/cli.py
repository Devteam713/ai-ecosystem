"""CLI: python3 -m researchagent <command> [files...] [--urls list.txt]
[--fetch-urls] [--question "..."]

Offline-first: local files are read; URLs in --urls are listed as
unavailable and NOT contacted unless --fetch-urls is passed explicitly.
JSON on stdout except `brief` (Markdown by default). Exit codes:
0 ok (unavailable sources/claims reported in-band), 2 usage/input error.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .brief import build_brief, render_markdown
from .claims import claim_evidence_table
from .contradictions import find_contradictions
from .quality import score_sources
from .sources import SourceError, load_sources, read_url_list

EXAMPLES = Path(__file__).resolve().parent.parent / "examples"
DEMO_FILES = ["synthetic_journal_study.md", "synthetic_industry_report.md",
              "synthetic_government_stats.md", "synthetic_vendor_blog.md"]
DEMO_QUESTION = "How did remote work affect worker productivity?"


def _demo() -> dict:
    sources = load_sources([EXAMPLES / f for f in DEMO_FILES])
    brief = build_brief(sources, question=DEMO_QUESTION)
    return {
        "demo": True,
        "data_label": "SYNTHETIC SAMPLE DATA - generated example "
                      "documents, not real research and not Erik's records",
        "question": DEMO_QUESTION,
        "coverage": {k: v for k, v in brief["coverage"].items()
                     if k != "sources"},
        "summary": brief["summary"],
        "contradictions": brief["contradictions"],
        "source_quality": [
            {"source_id": q["source_id"], "score": q["score"],
             "grade": q["grade"]} for q in brief["source_quality"]],
        "gaps_and_unavailable": brief["gaps_and_unavailable"],
        "full_brief_command": "python3 -m researchagent brief "
                              "examples/synthetic_*.md --question "
                              f"\"{DEMO_QUESTION}\"",
    }


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(
        prog="researchagent",
        description="Research briefs from supplied sources "
                    "(offline-first, cited, extractive).")
    sub = p.add_subparsers(dest="cmd", required=True)

    def add(name, help_text):
        sp = sub.add_parser(name, help=help_text)
        sp.add_argument("files", nargs="*",
                        help="local source files (.md/.txt/.json)")
        sp.add_argument("--urls", default=None,
                        help="file with one URL per line")
        sp.add_argument("--fetch-urls", action="store_true",
                        help="OPT-IN: actually fetch the --urls URLs "
                             "(default: listed unavailable, not fetched)")
        return sp

    sp = add("brief", "full research brief (Markdown or JSON)")
    sp.add_argument("--question", default="")
    sp.add_argument("--format", choices=["markdown", "json"],
                    default="markdown")
    sp.add_argument("--out", default=None, help="write brief to this file")
    add("claims", "claim/evidence table only (JSON)")
    add("contradictions", "contradiction flags only (JSON)")
    add("quality", "source quality rubric scores only (JSON)")
    sub.add_parser("demo", help="run on the labeled synthetic examples")

    args = p.parse_args(argv)
    try:
        if args.cmd == "demo":
            print(json.dumps(_demo(), indent=2, default=str))
            return 0
        urls = read_url_list(args.urls) if args.urls else []
        sources = load_sources(args.files, urls,
                               fetch_urls=args.fetch_urls)
        if args.cmd == "brief":
            brief = build_brief(sources, question=args.question,
                                fetch_urls=args.fetch_urls)
            text = (json.dumps(brief, indent=2, default=str)
                    if args.format == "json" else render_markdown(brief))
            if args.out:
                Path(args.out).write_text(text, encoding="utf-8")
                print(json.dumps({"written": args.out,
                                  "format": args.format}))
            else:
                print(text)
            return 0
        if args.cmd == "claims":
            out = claim_evidence_table(sources)
        elif args.cmd == "contradictions":
            out = find_contradictions(sources)
        elif args.cmd == "quality":
            out = {"source_quality": score_sources(sources)}
        else:  # pragma: no cover - argparse restricts choices
            p.error(f"unknown command {args.cmd}")
        print(json.dumps(out, indent=2, default=str))
        return 0
    except (SourceError, ValueError, OSError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
