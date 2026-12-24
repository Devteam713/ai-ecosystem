"""CLI: python3 -m productmgr <demo|add|list|score|release-notes|report>

JSON on stdout except `report`/`release-notes` (Markdown by default).
Exit 0 ok (unavailable values reported in-band), 2 usage/input error.
Store is a JSON file you own (--store, default product-store.json);
`demo` reads the labeled synthetic example and writes nothing.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .core import (ProductError, add_experiment, add_roadmap_item, add_story,
                   empty_store, load_store, rank_roadmap, release_notes,
                   save_store, set_metric)
from .report import build_report, render_markdown

EXAMPLES = Path(__file__).resolve().parent.parent / "examples"
DEFAULT_STORE = "product-store.json"


def _load_or_empty(path):
    return load_store(path) if Path(path).exists() else empty_store()


def main(argv=None) -> int:
    p = argparse.ArgumentParser(prog="productmgr",
                                description="Roadmap/RICE, backlog, release notes, metrics, experiments.")
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("demo", help="run on labeled synthetic sample data")
    for name, help_text in [("list", "list store contents as JSON"),
                            ("score", "RICE ranking"),
                            ("report", "full report (Markdown or JSON)")]:
        sp = sub.add_parser(name, help=help_text)
        sp.add_argument("--store", default=DEFAULT_STORE)
        if name == "score":
            sp.add_argument("--status", default=None)
            sp.add_argument("--quarter", default=None)
        if name == "report":
            sp.add_argument("--format", choices=["markdown", "json"], default="markdown")
            sp.add_argument("--out", default=None)
    sp = sub.add_parser("release-notes", help="release notes from completed items")
    sp.add_argument("--store", default=DEFAULT_STORE)
    sp.add_argument("--version", default=None)
    sp.add_argument("--date", default=None)
    sp.add_argument("--format", choices=["markdown", "json"], default="markdown")

    sp = sub.add_parser("add", help="add roadmap|story|experiment|metric")
    sp.add_argument("kind", choices=["roadmap", "story", "experiment", "metric"])
    sp.add_argument("--store", default=DEFAULT_STORE)
    sp.add_argument("--title", default=None)
    sp.add_argument("--quarter", default=None)
    sp.add_argument("--status", default=None)
    sp.add_argument("--type", dest="item_type", default="feature")
    sp.add_argument("--reach", type=float, default=None)
    sp.add_argument("--impact", type=float, default=None)
    sp.add_argument("--confidence", type=float, default=None,
                    help="0..1, e.g. 0.8")
    sp.add_argument("--effort", type=float, default=None, help="person-weeks")
    sp.add_argument("--owner", default=None)
    sp.add_argument("--description", default=None)
    sp.add_argument("--persona", default=None, help="As a ...")
    sp.add_argument("--need", default=None, help="I want ...")
    sp.add_argument("--benefit", default=None, help="So that ...")
    sp.add_argument("--acceptance", action="append", default=[],
                    help="acceptance criterion (repeatable)")
    sp.add_argument("--points", type=float, default=None)
    sp.add_argument("--roadmap-id", default=None)
    sp.add_argument("--name", default=None)
    sp.add_argument("--hypothesis", default=None)
    sp.add_argument("--metric", default=None)
    sp.add_argument("--baseline", type=float, default=None)
    sp.add_argument("--result", type=float, default=None)
    sp.add_argument("--decision", default="pending")
    sp.add_argument("--current", type=float, default=None)
    sp.add_argument("--target", type=float, default=None)
    sp.add_argument("--unit", default=None)
    sp.add_argument("--north-star", action="store_true")

    args = p.parse_args(argv)
    try:
        if args.cmd == "demo":
            store = load_store(EXAMPLES / "synthetic_product.json")
            report = build_report(store)
            print(json.dumps({"demo": True, **report}, indent=2, default=str))
            return 0
        if args.cmd == "add":
            store = _load_or_empty(args.store)
            if args.kind == "roadmap":
                out = add_roadmap_item(
                    store, args.title, args.quarter,
                    status=args.status or "planned", item_type=args.item_type,
                    reach=args.reach, impact=args.impact,
                    confidence=args.confidence, effort=args.effort,
                    owner=args.owner, description=args.description)
            elif args.kind == "story":
                out = add_story(store, args.persona, args.need, args.benefit,
                                acceptance_criteria=args.acceptance,
                                points=args.points,
                                status=args.status or "backlog",
                                title=args.title, roadmap_id=args.roadmap_id,
                                item_type=args.item_type)
            elif args.kind == "experiment":
                out = add_experiment(store, args.name, args.hypothesis,
                                     args.metric, baseline=args.baseline,
                                     result=args.result, decision=args.decision)
            else:
                out = set_metric(store, args.name, current=args.current,
                                 target=args.target, unit=args.unit,
                                 north_star=args.north_star)
            save_store(args.store, store)
            print(json.dumps({"added": out, "store": args.store}, indent=2))
            return 0
        store = load_store(args.store)
        if args.cmd == "list":
            print(json.dumps(store, indent=2, default=str))
        elif args.cmd == "score":
            print(json.dumps(rank_roadmap(store, status=args.status,
                                          quarter=args.quarter), indent=2))
        elif args.cmd == "release-notes":
            rn = release_notes(store, version=args.version, date=args.date)
            print(json.dumps(rn, indent=2) if args.format == "json"
                  else rn["markdown"], end="" if args.format != "json" else "\n")
        elif args.cmd == "report":
            report = build_report(store)
            text = (json.dumps(report, indent=2, default=str)
                    if args.format == "json" else render_markdown(report))
            if args.out:
                Path(args.out).write_text(text, encoding="utf-8")
                print(json.dumps({"written": args.out, "format": args.format}))
            else:
                print(text, end="" if text.endswith("\n") else "\n")
        return 0
    except (ProductError, ValueError, OSError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
