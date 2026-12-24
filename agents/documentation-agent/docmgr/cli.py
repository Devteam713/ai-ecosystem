"""CLI: python3 -m docmgr <demo|add|list|freshness|changelog|links|coverage|report>

JSON on stdout except `report`/`changelog` (Markdown by default). Exit 0
ok, 2 usage/input error. Store is a JSON file you own (--store, default
docs-store.json); `demo` reads the labeled synthetic example (as-of fixed
for stable numbers) and writes nothing. Link checks are local-files only.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .core import (DocsError, add_changelog_entry, add_doc,
                   add_required_topic, build_changelog, changelog_from_store,
                   check_local_links, coverage, empty_store, freshness,
                   load_store, parse_git_log, save_store)
from .report import build_report, render_markdown

EXAMPLES = Path(__file__).resolve().parent.parent / "examples"
DEFAULT_STORE = "docs-store.json"
DEMO_AS_OF = "2026-12-24"  # fixed so synthetic demo numbers are stable


def _load_or_empty(path):
    return load_store(path) if Path(path).exists() else empty_store()


def main(argv=None) -> int:
    p = argparse.ArgumentParser(
        prog="docmgr",
        description="Docs inventory, freshness/staleness, changelog "
                    "builder, local broken-link check, coverage checklist.")
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("demo", help="run on labeled synthetic sample data")
    for name in ("list", "freshness", "coverage", "report"):
        sp = sub.add_parser(name)
        sp.add_argument("--store", default=DEFAULT_STORE)
        sp.add_argument("--as-of", default=None, help="YYYY-MM-DD")
        sp.add_argument("--stale-after-days", type=int, default=90)
        if name == "report":
            sp.add_argument("--format", choices=["markdown", "json"],
                            default="markdown")
            sp.add_argument("--out", default=None)
            sp.add_argument("--links-dir", default=None,
                            help="also run local link check on this dir")
            sp.add_argument("--changelog-version", default=None)
    sp = sub.add_parser("changelog")
    sp.add_argument("--store", default=DEFAULT_STORE)
    sp.add_argument("--version", default=None)
    sp.add_argument("--git-log-file", default=None,
                    help="file with `git log --oneline` text to parse")
    sp.add_argument("--format", choices=["markdown", "json"],
                    default="markdown")
    sp = sub.add_parser("links", help="broken-link check on local files")
    sp.add_argument("path", help="local .md file or directory")

    sp = sub.add_parser("add", help="add doc|entry|topic")
    sp.add_argument("kind", choices=["doc", "entry", "topic"])
    sp.add_argument("--store", default=DEFAULT_STORE)
    sp.add_argument("--title", default=None)
    sp.add_argument("--path", default=None)
    sp.add_argument("--version", default=None)
    sp.add_argument("--updated", default=None)
    sp.add_argument("--owner", default=None)
    sp.add_argument("--category", default=None)
    sp.add_argument("--topic", action="append", default=[],
                    help="topic tag (repeatable); for add topic, the topic")
    sp.add_argument("--status", default="published")
    sp.add_argument("--text", default=None)
    sp.add_argument("--type", dest="entry_type", default="changed")
    sp.add_argument("--date", default=None)

    args = p.parse_args(argv)
    try:
        if args.cmd == "demo":
            store = load_store(EXAMPLES / "synthetic_docs.json")
            report = build_report(
                store, as_of=DEMO_AS_OF,
                links=check_local_links(EXAMPLES / "sample_docs"),
                changelog_version="v2.0")
            print(json.dumps({"demo": True, "as_of": DEMO_AS_OF, **report},
                             indent=2, default=str))
            return 0
        if args.cmd == "links":
            print(json.dumps(check_local_links(args.path), indent=2))
            return 0
        if args.cmd == "add":
            store = _load_or_empty(args.store)
            if args.kind == "doc":
                out = add_doc(store, args.title, path=args.path,
                              version=args.version, updated=args.updated,
                              owner=args.owner, category=args.category,
                              topics=args.topic, status=args.status)
            elif args.kind == "entry":
                out = add_changelog_entry(store, args.version, args.text,
                                          entry_type=args.entry_type,
                                          entry_date=args.date)
            else:
                if not args.topic:
                    raise DocsError("add topic needs --topic NAME")
                out = add_required_topic(store, args.topic[0])
            save_store(args.store, store)
            print(json.dumps({"added": out, "store": args.store}, indent=2))
            return 0
        if args.cmd == "changelog":
            if args.git_log_file:
                text = Path(args.git_log_file).read_text(encoding="utf-8")
                cl = build_changelog(parse_git_log(text),
                                     version=args.version)
            else:
                cl = changelog_from_store(load_store(args.store),
                                          version=args.version)
            print(json.dumps(cl, indent=2) if args.format == "json"
                  else cl["markdown"],
                  end="" if args.format != "json" else "\n")
            return 0
        store = load_store(args.store)
        if args.cmd == "list":
            print(json.dumps(store, indent=2, default=str))
        elif args.cmd == "freshness":
            print(json.dumps(freshness(
                store, as_of=args.as_of,
                stale_after_days=args.stale_after_days), indent=2))
        elif args.cmd == "coverage":
            print(json.dumps(coverage(store), indent=2))
        elif args.cmd == "report":
            report = build_report(
                store, as_of=args.as_of,
                stale_after_days=args.stale_after_days,
                links=(check_local_links(args.links_dir)
                       if args.links_dir else None),
                changelog_version=args.changelog_version)
            text = (json.dumps(report, indent=2, default=str)
                    if args.format == "json" else render_markdown(report))
            if args.out:
                Path(args.out).write_text(text, encoding="utf-8")
                print(json.dumps({"written": args.out,
                                  "format": args.format}))
            else:
                print(text, end="" if text.endswith("\n") else "\n")
        return 0
    except (DocsError, ValueError, OSError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
