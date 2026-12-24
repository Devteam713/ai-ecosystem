"""CLI: python3 -m events <command> ...  JSON on stdout
(except `run-of-show --format markdown`, which prints Markdown).
Exit 0 ok (unavailable reported in-band), 2 usage/input error."""
from __future__ import annotations
import argparse, json, sys
from pathlib import Path
from .register import load_register, save_register, get_event, event_index, add_event
from .budget import budget_summary, add_budget_item
from .guests import rsvp_summary, add_guest, set_guest_status
from .timeline import timeline, add_task
from .runofshow import run_of_show, run_of_show_markdown, add_schedule_item
EXAMPLES = Path(__file__).resolve().parent.parent / "examples"
DEMO_TODAY = "2026-03-01"  # fixed so demo overdue flags are reproducible


def _demo() -> dict:
    data = load_register(EXAMPLES / "synthetic_events.json")
    event = get_event(data)
    return {"demo": True, "data_label": data.get("_label"),
            "demo_today": DEMO_TODAY,
            "index": event_index(data),
            "budget": budget_summary(event),
            "rsvp": rsvp_summary(event),
            "timeline": timeline(event, today=DEMO_TODAY),
            "run_of_show": run_of_show(event)}


def main(argv=None) -> int:
    p = argparse.ArgumentParser(prog="events",
        description="Event register: budget, RSVP, vendor/task timeline, run-of-show.")
    sub = p.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("list"); s.add_argument("file")
    for name in ("budget", "rsvp", "timeline", "run-of-show", "summary"):
        s = sub.add_parser(name); s.add_argument("file")
        s.add_argument("--event", default=None)
        if name == "timeline" or name == "summary":
            s.add_argument("--today", default=None,
                           help="YYYY-MM-DD for overdue flags (default: today)")
        if name == "run-of-show":
            s.add_argument("--format", choices=("json", "markdown"), default="json")
    s = sub.add_parser("add-event"); s.add_argument("file")
    s.add_argument("--name", required=True); s.add_argument("--date", required=True)
    s.add_argument("--venue", default=""); s.add_argument("--capacity", type=int)
    s = sub.add_parser("add-budget"); s.add_argument("file")
    s.add_argument("--event", default=None); s.add_argument("--item", required=True)
    s.add_argument("--planned", type=float, required=True)
    s.add_argument("--category", default=""); s.add_argument("--actual", type=float)
    s.add_argument("--vendor", default="")
    s = sub.add_parser("add-guest"); s.add_argument("file")
    s.add_argument("--event", default=None); s.add_argument("--name", required=True)
    s.add_argument("--status", default="invited")
    s.add_argument("--party-size", type=int, default=1)
    s.add_argument("--contact", default="")
    s = sub.add_parser("set-rsvp"); s.add_argument("file")
    s.add_argument("--event", default=None); s.add_argument("--name", required=True)
    s.add_argument("--status", required=True)
    s = sub.add_parser("add-task"); s.add_argument("file")
    s.add_argument("--event", default=None); s.add_argument("--title", required=True)
    s.add_argument("--due", required=True); s.add_argument("--owner", default="")
    s.add_argument("--vendor", default=""); s.add_argument("--status", default="todo")
    s = sub.add_parser("add-schedule"); s.add_argument("file")
    s.add_argument("--event", default=None); s.add_argument("--time", required=True)
    s.add_argument("--title", required=True)
    s.add_argument("--duration-min", type=int)
    s.add_argument("--owner", default=""); s.add_argument("--notes", default="")
    sub.add_parser("demo")
    a = p.parse_args(argv)
    try:
        if a.cmd == "demo":
            out = _demo()
        else:
            data = load_register(a.file)
            if a.cmd == "list":
                out = event_index(data)
            elif a.cmd == "add-event":
                entry = add_event(data, a.name, a.date, venue=a.venue,
                                  capacity=a.capacity)
                save_register(a.file, data)
                out = {"added": {k: entry[k] for k in ("name", "date")},
                       "event_count": len(data["events"])}
            else:
                event = get_event(data, a.event)
                if a.cmd == "budget":
                    out = budget_summary(event)
                elif a.cmd == "rsvp":
                    out = rsvp_summary(event)
                elif a.cmd == "timeline":
                    out = timeline(event, today=a.today)
                elif a.cmd == "summary":
                    out = {"event": event.get("name"), "date": event.get("date"),
                           "budget": budget_summary(event),
                           "rsvp": rsvp_summary(event),
                           "timeline": timeline(event, today=a.today),
                           "run_of_show": run_of_show(event)}
                    if data.get("_label"):
                        out["data_label"] = data["_label"]
                elif a.cmd == "run-of-show":
                    if a.format == "markdown":
                        sys.stdout.write(run_of_show_markdown(event)); return 0
                    out = run_of_show(event)
                elif a.cmd == "add-budget":
                    entry = add_budget_item(event, a.item, a.planned,
                        category=a.category, actual=a.actual, vendor=a.vendor)
                    save_register(a.file, data); out = {"added": entry}
                elif a.cmd == "add-guest":
                    entry = add_guest(event, a.name, status=a.status,
                        party_size=a.party_size, contact=a.contact)
                    save_register(a.file, data); out = {"added": entry}
                elif a.cmd == "set-rsvp":
                    entry = set_guest_status(event, a.name, a.status)
                    save_register(a.file, data); out = {"updated": entry}
                elif a.cmd == "add-task":
                    entry = add_task(event, a.title, a.due, owner=a.owner,
                                     vendor=a.vendor, status=a.status)
                    save_register(a.file, data); out = {"added": entry}
                elif a.cmd == "add-schedule":
                    entry = add_schedule_item(event, a.time, a.title,
                        duration_min=a.duration_min, owner=a.owner, notes=a.notes)
                    save_register(a.file, data); out = {"added": entry}
        print(json.dumps(out, indent=2, default=str)); return 0
    except (ValueError, OSError, KeyError, json.JSONDecodeError) as e:
        print(f"error: {e}", file=sys.stderr); return 2


if __name__ == "__main__":
    raise SystemExit(main())
