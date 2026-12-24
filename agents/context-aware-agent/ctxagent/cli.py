"""argparse CLI. JSON on stdout; exit 0 ok, 2 usage/input error."""
from __future__ import annotations

import argparse
import json
import sys

from .demo import run_demo
from .ranking import context_pack
from .signals import KINDS, SOURCES, ContextError, Store, parse_time, snapshot
from .suggest import suggestions


def _print(obj):
    print(json.dumps(obj, indent=2, default=str))


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="ctxagent",
                                description="Context-Aware Agent (local signals only)")
    p.add_argument("--store", default="context/signals.json",
                   help="signal store path (default context/signals.json)")
    sub = p.add_subparsers(dest="cmd", required=True)

    i = sub.add_parser("init", help="create store (only time source on by default)")
    i.add_argument("--timezone", default="UTC")

    s = sub.add_parser("snapshot", help="signals with age/TTL/stale + conflicts")
    s.add_argument("--now", help="ISO timestamp override (testing/replay)")

    pk = sub.add_parser("pack", help="ranked context pack under a token budget")
    pk.add_argument("query")
    pk.add_argument("--budget", type=int, default=800)
    pk.add_argument("--now")

    sg = sub.add_parser("suggest", help="deterministic proactive suggestions")
    sg.add_argument("--now")

    a = sub.add_parser("add-signal", help="add one signal (source must be opted in)")
    a.add_argument("--kind", required=True, choices=KINDS)
    a.add_argument("--title", required=True)
    a.add_argument("--text", default="")
    a.add_argument("--source", choices=SOURCES)
    a.add_argument("--observed-at")
    a.add_argument("--ttl", type=int, dest="ttl_seconds")
    a.add_argument("--critical", action="store_true")
    a.add_argument("--meta", help="JSON object, e.g. '{\"battery_pct\": 42}'")

    ing = sub.add_parser("ingest", help="ingest a JSON signals/calendar file or text note")
    ing.add_argument("path")
    ing.add_argument("--kind", choices=KINDS)
    ing.add_argument("--source", choices=SOURCES)

    so = sub.add_parser("sources", help="list opt-in sources, or toggle one")
    so.add_argument("--enable", choices=SOURCES)
    so.add_argument("--disable", choices=SOURCES)

    sub.add_parser("demo", help="labeled-sample demo with measured numbers")
    return p


def main(argv=None) -> int:
    args = build_parser().parse_args(argv)
    try:
        if args.cmd == "demo":
            _print(run_demo())
            return 0
        if args.cmd == "init":
            store = Store.load(args.store, create=True)
            store.data["timezone"] = args.timezone
            store.save()
            _print({"store": args.store, "timezone": args.timezone,
                    "sources": store.data["sources"],
                    "note": "only time is on; opt in per source: sources --enable calendar"})
            return 0
        store = Store.load(args.store)
        now = parse_time(args.now) if getattr(args, "now", None) else None
        if args.cmd == "snapshot":
            _print(snapshot(store, now=now))
        elif args.cmd == "pack":
            _print(context_pack(store, args.query, token_budget=args.budget, now=now))
        elif args.cmd == "suggest":
            _print(suggestions(store, now=now))
        elif args.cmd == "add-signal":
            meta = json.loads(args.meta) if args.meta else {}
            if not isinstance(meta, dict):
                raise ContextError("--meta must be a JSON object")
            _print(store.add_signal(args.kind, args.title, args.text,
                                    source=args.source,
                                    observed_at=args.observed_at,
                                    ttl_seconds=args.ttl_seconds,
                                    critical=args.critical, meta=meta))
        elif args.cmd == "ingest":
            _print(store.ingest_file(args.path, kind=args.kind, source=args.source))
        elif args.cmd == "sources":
            if args.enable:
                store.set_source(args.enable, True)
            if args.disable:
                store.set_source(args.disable, False)
            _print({"sources": store.data["sources"],
                    "note": "disabled sources are neither ingested nor shown"})
        return 0
    except (ContextError, ValueError, OSError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
