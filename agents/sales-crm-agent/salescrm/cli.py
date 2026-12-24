"""CLI: python3 -m salescrm <command> ...

JSON on stdout except `report` (Markdown by default). Exit codes:
0 ok (unavailable metrics are reported in-band), 2 usage/input error.
File commands read a CSV/JSON export; store commands use a local JSON
store the user owns. Nothing connects to a hosted CRM.
"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import date
from pathlib import Path

from .core import (activity_summary, conversion, deal_velocity, followups,
                   pipeline, score_leads, stale_deals, weighted_forecast)
from .ingest import (IngestError, export_deals, load_activities,
                     load_dataset, parse_date)
from .report import analyze, render_markdown
from .store import (add_deal, import_into_store, load_store, log_activity,
                    set_stage, store_deals)

EXAMPLES = Path(__file__).resolve().parent.parent / "examples"
DEMO_AS_OF = date(2026, 12, 24)


def _as_of(raw):
    if not raw:
        return date.today()
    d = parse_date(raw)
    if d is None:
        raise IngestError(f"unparseable --as-of date {raw!r} (YYYY-MM-DD)")
    return d


def _demo() -> dict:
    ds = load_dataset(EXAMPLES / "synthetic_deals.csv")
    acts, _ = load_activities(EXAMPLES / "synthetic_activities.csv")
    rep = analyze(ds, DEMO_AS_OF, activities=acts)
    return {
        "demo": True,
        "data_label": "SYNTHETIC SAMPLE DATA - generated example, not "
                      "Erik's or any real business's CRM records",
        "deals_file": "examples/synthetic_deals.csv",
        "activities_file": "examples/synthetic_activities.csv",
        "as_of": DEMO_AS_OF.isoformat(),
        "coverage": rep["coverage"],
        "pipeline": rep["pipeline"],
        "weighted_forecast": rep["weighted_forecast"],
        "deal_velocity": rep["deal_velocity"],
        "top_scored_open_leads": rep["top_scored_open_leads"][:5],
        "followups": rep["followups"],
        "stale": rep["stale"],
        "conversion": rep["conversion"],
        "activity_log": rep["activity_log"],
    }


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(
        prog="salescrm",
        description="Sales CRM over CSV/JSON exports + a local JSON store.")
    sub = p.add_subparsers(dest="cmd", required=True)

    def add_file(name, help_text):
        sp = sub.add_parser(name, help=help_text)
        sp.add_argument("file", help="CSV or JSON deals/leads file")
        sp.add_argument("--map", default=None,
                        help="explicit mapping, e.g. value=deal_amount,"
                             "stage=pipeline_stage")
        sp.add_argument("--as-of", default=None,
                        help="reference date YYYY-MM-DD (default today)")
        return sp

    sp = add_file("analyze", "coverage + pipeline + forecast + velocity + "
                             "scores + follow-ups + stale + conversion")
    sp.add_argument("--activities", default=None,
                    help="optional activities CSV/JSON")
    sp.add_argument("--stale-days", type=int, default=14)
    add_file("pipeline", "deals/value/weighted value by stage")
    sp = add_file("score", "lead scoring with transparent rules")
    sp.add_argument("--min-score", type=float, default=None)
    sp.add_argument("--all", action="store_true",
                    help="include won/lost (default open only)")
    add_file("forecast", "weighted forecast + deal velocity")
    sp = add_file("followups", "follow-ups due + upcoming")
    sp.add_argument("--upcoming-days", type=int, default=7)
    sp = add_file("stale", "stale / overdue / past-close flags")
    sp.add_argument("--stale-days", type=int, default=14)
    add_file("conversion", "conversion by stage (snapshot) and source")
    sp = add_file("export", "export normalized deals to CSV/JSON")
    sp.add_argument("--out", required=True, help="output .csv or .json path")
    sp = add_file("report", "full report as Markdown or JSON")
    sp.add_argument("--format", choices=["markdown", "json"],
                    default="markdown")
    sp.add_argument("--out", default=None)
    sp.add_argument("--activities", default=None)

    sp = sub.add_parser("import", help="import a CSV/JSON file into a "
                                       "local JSON store (merge by id)")
    sp.add_argument("file"); sp.add_argument("--store", required=True)
    sp.add_argument("--map", default=None)

    sp = sub.add_parser("add", help="add one deal to the store")
    sp.add_argument("--store", required=True)
    for flag in ("id", "name", "company", "email", "source", "stage",
                 "owner"):
        sp.add_argument(f"--{flag}", default=None)
    sp.add_argument("--value", type=float, default=None)
    sp.add_argument("--employees", type=float, default=None)
    sp.add_argument("--next-follow-up-date", default=None)
    sp.add_argument("--expected-close-date", default=None)

    sp = sub.add_parser("stage", help="move a deal to a stage (logs activity)")
    sp.add_argument("--store", required=True)
    sp.add_argument("--id", required=True)
    sp.add_argument("--to", required=True, dest="to_stage")
    sp.add_argument("--date", default=None)

    sp = sub.add_parser("log", help="log an activity against a deal")
    sp.add_argument("--store", required=True)
    sp.add_argument("--id", required=True)
    sp.add_argument("--type", required=True, dest="type_")
    sp.add_argument("--note", default=None)
    sp.add_argument("--date", default=None)
    sp.add_argument("--owner", default=None)
    sp.add_argument("--next-follow-up", default=None)

    sp = sub.add_parser("activities", help="activity log from the store")
    sp.add_argument("--store", required=True)
    sp.add_argument("--id", default=None, help="only this deal")

    sp = sub.add_parser("list", help="list deals in the store")
    sp.add_argument("--store", required=True)
    sp.add_argument("--stage", default=None)

    sub.add_parser("demo", help="run on the labeled synthetic example data")

    args = p.parse_args(argv)
    try:
        if args.cmd == "demo":
            print(json.dumps(_demo(), indent=2, default=str))
            return 0
        if args.cmd == "import":
            out = import_into_store(args.store, args.file, args.map)
        elif args.cmd == "add":
            fields = {"id": args.id, "name": args.name,
                      "company": args.company, "email": args.email,
                      "source": args.source, "stage": args.stage,
                      "owner": args.owner, "value": args.value,
                      "employees": args.employees,
                      "next_follow_up_date": args.next_follow_up_date,
                      "expected_close_date": args.expected_close_date}
            out = add_deal(args.store, fields)
        elif args.cmd == "stage":
            out = set_stage(args.store, args.id, args.to_stage, args.date)
        elif args.cmd == "log":
            out = log_activity(args.store, args.id, args.type_, args.note,
                               args.date, args.owner, args.next_follow_up)
        elif args.cmd == "activities":
            store = load_store(args.store)
            acts = store["activities"]
            if args.id:
                acts = [a for a in acts if str(a.get("deal_id")) == args.id]
            out = {"store": args.store, "activities": acts,
                   "summary": activity_summary(
                       store_deals(store),
                       [{**a, "date": parse_date(a.get("date"))}
                        for a in store["activities"]])}
        elif args.cmd == "list":
            store = load_store(args.store)
            deals = store["deals"]
            if args.stage:
                deals = [d for d in deals if d.get("stage") == args.stage]
            out = {"store": args.store, "deals": deals,
                   "count": len(deals)}
        else:
            ds = load_dataset(args.file, map_override=args.map)
            as_of = _as_of(args.as_of)
            acts = None
            if getattr(args, "activities", None):
                acts, _ = load_activities(args.activities)
            if args.cmd == "analyze":
                out = analyze(ds, as_of, activities=acts,
                              stale_days=args.stale_days)
            elif args.cmd == "pipeline":
                out = {"coverage": ds.coverage(),
                       **pipeline(ds.deals, as_of)}
            elif args.cmd == "score":
                out = {"coverage": ds.coverage(),
                       **score_leads(ds.deals, as_of,
                                     min_score=args.min_score,
                                     open_only=not args.all)}
            elif args.cmd == "forecast":
                out = {"coverage": ds.coverage(),
                       "weighted_forecast": weighted_forecast(ds.deals),
                       "deal_velocity": deal_velocity(ds.deals)}
            elif args.cmd == "followups":
                out = {"coverage": ds.coverage(),
                       **followups(ds.deals, as_of, args.upcoming_days)}
            elif args.cmd == "stale":
                out = {"coverage": ds.coverage(),
                       **stale_deals(ds.deals, as_of, args.stale_days)}
            elif args.cmd == "conversion":
                out = {"coverage": ds.coverage(),
                       **conversion(ds.deals)}
            elif args.cmd == "export":
                out = {"coverage": ds.coverage(),
                       **export_deals(ds.deals, args.out)}
            elif args.cmd == "report":
                rep = analyze(ds, as_of, activities=acts)
                text = (json.dumps(rep, indent=2, default=str)
                        if args.format == "json" else render_markdown(rep))
                if args.out:
                    Path(args.out).write_text(text, encoding="utf-8")
                    print(json.dumps({"written": args.out,
                                      "format": args.format}))
                else:
                    print(text)
                return 0
            else:  # pragma: no cover
                p.error(f"unknown command {args.cmd}")
        print(json.dumps(out, indent=2, default=str))
        return 0
    except (IngestError, ValueError, OSError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
