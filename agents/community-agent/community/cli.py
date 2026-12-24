"""CLI: python3 -m community <command>. JSON stdout; exit 2 on input error.
Moderation/announcement commands record decisions only - nothing executes
or posts, and a named approver is required."""
from __future__ import annotations
import argparse, json, sys
from pathlib import Path
from .core import (load_rows, member_analytics, ModerationQueue,
                   AnnouncementCalendar, engagement_report)
EXAMPLES = Path(__file__).resolve().parent.parent / "examples"

def demo():
    members = load_rows((EXAMPLES / "synthetic_members.csv").read_text())
    d = json.loads((EXAMPLES / "synthetic_community.json").read_text())
    q = ModerationQueue(d["moderation"])
    q.decide("m1", "approve", approver="demo-approver (synthetic)")
    cal = AnnouncementCalendar(d["announcements"])
    cal.approve("a1", approver="demo-approver (synthetic)")
    cal.schedule("a1", "2027-01-05T09:00:00")
    return {"demo": True, "data_label": d["_label"],
            "members": member_analytics(members),
            "moderation_queue": q.state(), "announcements": cal.state(),
            "engagement": engagement_report(d["engagement"])}

def main(argv=None):
    p = argparse.ArgumentParser(prog="community", description="Community analytics + approval-gated queues over supplied exports.")
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("demo", help="labeled synthetic sample")
    for name in ("members", "engagement"):
        sp = sub.add_parser(name); sp.add_argument("file", help="CSV/JSON export")
    sp = sub.add_parser("moderate", help="record a moderation decision (not executed)")
    sp.add_argument("file"); sp.add_argument("item_id")
    sp.add_argument("decision", choices=["approve", "reject"])
    sp.add_argument("--approver", required=True, help="named human approver")
    sp = sub.add_parser("announce", help="approve/schedule a draft (never auto-posts)")
    sp.add_argument("file"); sp.add_argument("item_id")
    sp.add_argument("--approver", required=True, help="named human approver")
    sp.add_argument("--schedule", default=None, help="ISO datetime to calendar it")
    a = p.parse_args(argv)
    try:
        if a.cmd == "demo": out = demo()
        elif a.cmd in ("members", "engagement"):
            rows = load_rows(Path(a.file).read_text(encoding="utf-8"))
            out = member_analytics(rows) if a.cmd == "members" else engagement_report(rows)
        else:
            d = json.loads(Path(a.file).read_text(encoding="utf-8"))
            if a.cmd == "moderate":
                q = ModerationQueue(d.get("moderation", []))
                out = q.decide(a.item_id, a.decision, approver=a.approver)
            else:
                cal = AnnouncementCalendar(d.get("announcements", []))
                out = cal.approve(a.item_id, approver=a.approver)
                if a.schedule: out = cal.schedule(a.item_id, a.schedule)
        print(json.dumps(out, indent=2, default=str)); return 0
    except (ValueError, KeyError, OSError, json.JSONDecodeError) as e:
        print(f"error: {e}", file=sys.stderr); return 2

if __name__ == "__main__":
    raise SystemExit(main())
