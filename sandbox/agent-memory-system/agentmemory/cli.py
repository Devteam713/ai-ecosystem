"""CLI: JSON out, exit 0 ok / 1 error / 2 usage-gate."""
from __future__ import annotations

import argparse
import json
import sys

from .core import MemoryError_, MemoryStore, verify_local
from .evaluate import run_eval


def main(argv=None) -> int:
    p = argparse.ArgumentParser(prog="agentmemory")
    p.add_argument("--db", default="memory.db", help="single store file")
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("init")
    a = sub.add_parser("add"); a.add_argument("title"); a.add_argument("--body", required=True)
    a.add_argument("--scope", default="global"); a.add_argument("--kind", default="fact")
    a.add_argument("--author", default="unknown"); a.add_argument("--tags", default="")
    a.add_argument("--authority", type=float, default=0.5)
    a.add_argument("--source", default=""); a.add_argument("--supersedes")
    for name in ("search", "pack", "gaps"):
        s = sub.add_parser(name); s.add_argument("query")
        s.add_argument("--agent"); s.add_argument("--project")
        if name == "pack":
            s.add_argument("--budget", type=int, default=800)
    sub.add_parser("gap-ledger")
    f = sub.add_parser("feed"); f.add_argument("--since", type=int, default=0)
    f.add_argument("--agent"); f.add_argument("--project")
    h = sub.add_parser("handoff"); h.add_argument("title")
    h.add_argument("--from", dest="from_agent", required=True)
    h.add_argument("--to", dest="to_agent", required=True)
    h.add_argument("--body", required=True); h.add_argument("--records", default="")
    ac = sub.add_parser("accept"); ac.add_argument("handoff_id")
    ac.add_argument("--agent", required=True)
    pr = sub.add_parser("promote"); pr.add_argument("record_id")
    pr.add_argument("--to", required=True); pr.add_argument("--author", required=True)
    pr.add_argument("--approved", action="store_true")
    im = sub.add_parser("import-datapack"); im.add_argument("path")
    im.add_argument("--project")
    ex = sub.add_parser("export-bundle"); ex.add_argument("path")
    ib = sub.add_parser("import-bundle"); ib.add_argument("path")
    co = sub.add_parser("cost"); co.add_argument("tasks", nargs="+")
    co.add_argument("--budget", type=int, default=800)
    co.add_argument("--agent"); co.add_argument("--project")
    co.add_argument("--price-per-1k", type=float, default=0.0)
    sub.add_parser("stats"); sub.add_parser("eval"); sub.add_parser("verify-local")
    args = p.parse_args(argv)
    try:
        if args.cmd == "eval":
            out = run_eval()
            print(json.dumps(out, indent=1))
            return 0 if out["pass"] else 1
        if args.cmd == "verify-local":
            out = verify_local()
            print(json.dumps(out, indent=1))
            return 0 if out["stdlib_only"] else 1
        with MemoryStore(args.db) as store:
            if args.cmd == "init":
                out = store.stats()
            elif args.cmd == "add":
                out = store.add(args.title, args.body, scope=args.scope,
                                kind=args.kind, author=args.author,
                                tags=[t for t in args.tags.split(",") if t],
                                authority=args.authority, source=args.source,
                                supersedes=args.supersedes)
            elif args.cmd in ("search", "gaps"):
                out = store.search(args.query, agent=args.agent,
                                   project=args.project)
                if args.cmd == "gaps":
                    out = {k: out[k] for k in
                           ("query", "coverage", "covered_terms",
                            "uncovered_terms", "confidence", "abstained",
                            "gap_note", "records_visible")}
            elif args.cmd == "pack":
                out = store.pack(args.query, budget=args.budget,
                                 agent=args.agent, project=args.project)
            elif args.cmd == "gap-ledger":
                out = store.gap_ledger()
            elif args.cmd == "feed":
                out = store.feed(since=args.since, agent=args.agent,
                                 project=args.project)
            elif args.cmd == "handoff":
                out = store.handoff(args.from_agent, args.to_agent, args.title,
                                    args.body,
                                    [r for r in args.records.split(",") if r])
            elif args.cmd == "accept":
                out = store.accept_handoff(args.handoff_id, agent=args.agent)
            elif args.cmd == "promote":
                out = store.promote(args.record_id, args.to,
                                    author=args.author, approved=args.approved)
                print(json.dumps(out, indent=1))
                return 0 if out.get("moved") or out.get("scope") == args.to else 2
            elif args.cmd == "import-datapack":
                out = store.import_datapack(args.path, project=args.project)
            elif args.cmd == "export-bundle":
                out = store.export_bundle(args.path)
            elif args.cmd == "import-bundle":
                out = store.import_bundle(args.path)
            elif args.cmd == "cost":
                out = store.cost(args.tasks, budget=args.budget,
                                 agent=args.agent, project=args.project,
                                 price_per_1k=args.price_per_1k)
            elif args.cmd == "stats":
                out = store.stats()
            else:  # pragma: no cover
                return 2
        print(json.dumps(out, indent=1, default=str))
        return 0
    except MemoryError_ as e:
        print(json.dumps({"error": str(e)}))
        return 1
    except (OSError, ValueError, KeyError) as e:
        print(json.dumps({"error": f"{type(e).__name__}: {e}"}))
        return 1


if __name__ == "__main__":
    sys.exit(main())
