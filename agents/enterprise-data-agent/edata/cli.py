"""CLI: python3 -m edata --catalog catalog/catalog.json <command> ...

Exit codes: 0 ok, 1 quality checks failed, 2 usage/input error
(clean `error: ...` on stderr, no traceback). Output is JSON on stdout
except `query --format table`.
"""
from __future__ import annotations

import argparse
import json
import os
import sys

from .audit import audit_path_for, log_event, read_events
from .catalog import Catalog
from .demo import run_demo
from .profile import profile_dataset
from .quality import quality_report
from .query import parse_filter, query_dataset, render_table
from .readers import DataError, load_rows

DEFAULT_CATALOG = "catalog/catalog.json"


def _actor(args) -> str:
    return args.actor or os.environ.get("USER", "local")


def _audit(args, action, dataset=None, detail=None):
    log_event(args.audit or audit_path_for(args.catalog),
              _actor(args), action, dataset, detail)


def _load(args, name):
    cat = Catalog.load(args.catalog)
    rec = cat.check_access(name, _actor(args))
    columns, rows = load_rows(rec["path"], rec["format"], rec.get("table"))
    return cat, rec, columns, rows


def _main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="edata")
    ap.add_argument("--catalog", default=DEFAULT_CATALOG)
    ap.add_argument("--actor", default=None,
                    help="actor name for audit + restricted-policy gate "
                         "(default $USER)")
    ap.add_argument("--audit", default=None,
                    help="audit JSONL path (default <catalog>.audit.jsonl)")
    sub = ap.add_subparsers(dest="cmd", required=True)

    p = sub.add_parser("register")
    p.add_argument("name"); p.add_argument("path")
    p.add_argument("--owner", default=""); p.add_argument("--tag", action="append", default=[])
    p.add_argument("--access", default="internal",
                   choices=["public", "internal", "restricted"])
    p.add_argument("--description", default="")
    p.add_argument("--format", choices=["csv", "json", "sqlite"], default=None)
    p.add_argument("--table", default=None, help="sqlite table (default first)")
    p.add_argument("--replace", action="store_true")

    sub.add_parser("list")

    p = sub.add_parser("profile"); p.add_argument("name")

    p = sub.add_parser("quality"); p.add_argument("name")
    p.add_argument("--key", default=None, help="key column for duplicate check")
    p.add_argument("--sla-hours", type=float, default=None)
    p.add_argument("--min-completeness", type=float, default=0.95)
    p.add_argument("--rule", action="append", default=[],
                   help='JSON rule, repeatable, e.g. '
                        '\'{"column":"age","type":"range","min":0,"max":120}\'')
    p.add_argument("--rules-file", default=None, help="JSON list of rules")

    p = sub.add_parser("lineage")
    p.add_argument("action", choices=["add", "show"])
    p.add_argument("name", nargs="?", default=None,
                   help="dataset for show; source for add")
    p.add_argument("--transform", default=""); p.add_argument("--output", default="")
    p.add_argument("--note", default="")

    p = sub.add_parser("query"); p.add_argument("name")
    p.add_argument("--where", action="append", default=[],
                   help="'column op value', repeatable (ANDed)")
    p.add_argument("--columns", default=None, help="comma-separated select list")
    p.add_argument("--limit", type=int, default=100)
    p.add_argument("--order-by", default=None); p.add_argument("--desc", action="store_true")
    p.add_argument("--format", choices=["json", "table"], default="json")
    p.add_argument("--mask-pii", action="store_true",
                   help="mask PII-shaped values in returned rows")

    p = sub.add_parser("audit"); p.add_argument("--limit", type=int, default=50)
    sub.add_parser("demo")

    args = ap.parse_args(argv)
    try:
        if args.cmd == "demo":
            print(json.dumps(run_demo(), indent=2, default=str))
            return 0
        if args.cmd == "register":
            cat = Catalog.load(args.catalog)
            rec = cat.register(args.name, args.path, owner=args.owner,
                               tags=args.tag, access_policy=args.access,
                               description=args.description, fmt=args.format,
                               table=args.table, replace=args.replace)
            _audit(args, "register", args.name,
                   {"format": rec["format"], "access_policy": rec["access_policy"]})
            print(json.dumps(rec, indent=2))
            return 0
        if args.cmd == "list":
            cat = Catalog.load(args.catalog)
            datasets = cat.list_datasets()
            _audit(args, "catalog_list", None, {"count": len(datasets)})
            print(json.dumps({"datasets": datasets,
                              "lineage_edges": len(cat.data["lineage"])}, indent=2))
            return 0
        if args.cmd == "profile":
            _, _, columns, rows = _load(args, args.name)
            _audit(args, "profile", args.name, {"rows": len(rows)})
            print(json.dumps(profile_dataset(args.name, columns, rows), indent=2))
            return 0
        if args.cmd == "quality":
            _, rec, columns, rows = _load(args, args.name)
            rules = []
            if args.rules_file:
                with open(args.rules_file, encoding="utf-8") as f:
                    rules = json.load(f)
                if not isinstance(rules, list):
                    raise DataError("--rules-file must contain a JSON list of rules")
            for raw in args.rule:
                try:
                    rules.append(json.loads(raw))
                except json.JSONDecodeError as e:
                    raise DataError(f"--rule is not valid JSON: {e}") from e
            report = quality_report(args.name, rec["path"], columns, rows,
                                    rules=rules, key=args.key,
                                    sla_hours=args.sla_hours,
                                    min_completeness=args.min_completeness)
            _audit(args, "quality", args.name,
                   {"score": report["quality_score"], "passed": report["passed"]})
            print(json.dumps(report, indent=2))
            return 0 if report["passed"] else 1
        if args.cmd == "lineage":
            cat = Catalog.load(args.catalog)
            if args.action == "add":
                if not args.name or not args.output:
                    raise DataError("lineage add needs SOURCE and --output OUTPUT "
                                    "(--transform names the step)")
                edge = cat.add_lineage(args.name, args.transform or "transform",
                                       args.output, note=args.note)
                _audit(args, "lineage_add", args.output,
                       {"source": args.name, "transform": edge["transform"]})
                print(json.dumps(edge, indent=2))
            else:
                if not args.name:
                    raise DataError("lineage show needs a dataset name")
                _audit(args, "lineage_show", args.name)
                print(json.dumps(cat.lineage(args.name), indent=2))
            return 0
        if args.cmd == "query":
            cat = Catalog.load(args.catalog)
            rec = cat.check_access(args.name, _actor(args))
            filters = [parse_filter(w) for w in args.where]
            select = ([c.strip() for c in args.columns.split(",") if c.strip()]
                      if args.columns else None)
            result = query_dataset(rec, filters=filters, select=select,
                                   limit=args.limit, order_by=args.order_by,
                                   desc=args.desc, mask_pii=args.mask_pii)
            # Audit columns/operators only — never filter values.
            _audit(args, "query", args.name,
                   {"filters": result["filters"], "returned": result["returned"],
                    "pii_masked": result["pii_masked"]})
            print(render_table(result) if args.format == "table"
                  else json.dumps(result, indent=2, default=str))
            return 0
        if args.cmd == "audit":
            events = read_events(args.audit or audit_path_for(args.catalog),
                                 limit=args.limit)
            print(json.dumps({"events": events}, indent=2))
            return 0
    except DataError as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    except (OSError, json.JSONDecodeError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    return 2


def main(argv=None) -> int:
    return _main(argv)


if __name__ == "__main__":
    raise SystemExit(main())
