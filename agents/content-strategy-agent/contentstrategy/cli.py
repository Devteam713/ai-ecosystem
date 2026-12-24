"""CLI: python3 -m contentstrategy <command> ... JSON stdout, exit 0/2."""
from __future__ import annotations
import argparse, json, sys, tempfile
from pathlib import Path
from .core import Calendar, ContentError, inventory, load_rows, repurpose_plan, score_topics

EXAMPLES = Path(__file__).resolve().parent.parent / "examples"
DEFAULT_CAL = "editorial-calendar.json"

def _demo():
    topics = score_topics(load_rows(EXAMPLES / "synthetic_topics.csv"))
    inv = inventory(load_rows(EXAMPLES / "synthetic_inventory.csv"), as_of="2026-12-24")
    with tempfile.TemporaryDirectory() as tmp:
        cal = Calendar(Path(tmp) / "cal.json")
        cal.add("Synthetic launch guide", "2026-12-28", "article", "blog")
        cal.add("Synthetic customer story", "2027-01-20", "video", "youtube")
        cal_out = cal.list()
    return {"demo": True,
            "data_label": "SYNTHETIC SAMPLE DATA - generated example, not Erik's records",
            "topic_scoring": topics, "inventory": inv, "calendar_demo": cal_out,
            "repurpose_demo": repurpose_plan("Synthetic launch guide", "article")}

def main(argv=None):
    p = argparse.ArgumentParser(prog="contentstrategy",
        description="Editorial calendar, topic scoring, repurposing, inventory freshness. Never publishes.")
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("demo")
    for name in ("score-topics", "inventory"):
        sp = sub.add_parser(name); sp.add_argument("file")
        if name == "inventory":
            sp.add_argument("--as-of", default=None)
            sp.add_argument("--fresh-days", type=int, default=90)
            sp.add_argument("--stale-days", type=int, default=180)
    sp = sub.add_parser("repurpose"); sp.add_argument("--title", required=True)
    sp.add_argument("--format", default="article"); sp.add_argument("--exclude", default=None)
    sp = sub.add_parser("calendar-add"); sp.add_argument("--calendar", default=DEFAULT_CAL)
    sp.add_argument("--title", required=True); sp.add_argument("--date", required=True)
    sp.add_argument("--format", default="article"); sp.add_argument("--channel", default=None)
    sp.add_argument("--owner", default=None)
    sp = sub.add_parser("calendar-list"); sp.add_argument("--calendar", default=DEFAULT_CAL)
    sp.add_argument("--from", dest="date_from", default=None); sp.add_argument("--to", default=None)
    sp.add_argument("--status", default=None)
    sp = sub.add_parser("calendar-status"); sp.add_argument("--calendar", default=DEFAULT_CAL)
    sp.add_argument("id"); sp.add_argument("--status", required=True)
    args = p.parse_args(argv)
    try:
        if args.cmd == "demo": out = _demo()
        elif args.cmd == "score-topics": out = score_topics(load_rows(args.file))
        elif args.cmd == "inventory":
            out = inventory(load_rows(args.file), as_of=args.as_of,
                            fresh_days=args.fresh_days, stale_days=args.stale_days)
        elif args.cmd == "repurpose":
            out = repurpose_plan(args.title, args.format,
                                 args.exclude.split(",") if args.exclude else None)
        elif args.cmd == "calendar-add":
            out = Calendar(args.calendar).add(args.title, args.date, args.format,
                                              args.channel, args.owner)
        elif args.cmd == "calendar-list":
            out = Calendar(args.calendar).list(args.date_from, args.to, args.status)
        elif args.cmd == "calendar-status":
            out = Calendar(args.calendar).set_status(args.id, args.status)
        print(json.dumps(out, indent=2, default=str)); return 0
    except (ContentError, ValueError, OSError, json.JSONDecodeError) as e:
        print(f"error: {e}", file=sys.stderr); return 2

if __name__ == "__main__":
    raise SystemExit(main())
