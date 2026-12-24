"""CLI: python3 -m podcastagent <command> ... JSON stdout, exit 0/2.
Never publishes; guest PII masked in every output."""
from __future__ import annotations
import argparse, json, sys, tempfile
from pathlib import Path
from .core import PUBLISH_CHECKLIST, PodcastError, Store, plan_episode, show_notes

EXAMPLES = Path(__file__).resolve().parent.parent / "examples"
DEFAULT_STORE = "podcast-store.json"

def _demo():
    plan = plan_episode("Synthetic demo episode", topic="synthetic launch lessons",
                        segments=["intro", "main discussion", "guest story", "closing"],
                        target_minutes=30)
    notes = show_notes("Synthetic demo episode",
                       (EXAMPLES / "synthetic_outline.txt").read_text(encoding="utf-8"))
    with tempfile.TemporaryDirectory() as tmp:
        s = Store(Path(tmp) / "store.json")
        g = s.guest_add("Synthetic Guest", email="guest@example.invalid",
                        phone="555-010-1234", topic="synthetic topic", status="confirmed")
        e = s.episode_add("Synthetic demo episode", guest_id=g["id"],
                          planned_for="2026-12-28")
        for item in PUBLISH_CHECKLIST:
            s.episode_check(e["id"], item)
        s.episode_approve(e["id"], approved_by="Erik (synthetic demo)")
        ready = s.episode_ready(e["id"])
        guests = s.guest_list()
    return {"demo": True,
            "data_label": "SYNTHETIC SAMPLE DATA - generated example, not Erik's records",
            "plan": plan, "show_notes": notes, "guests": guests,
            "episode": ready, "published": False}

def main(argv=None):
    p = argparse.ArgumentParser(prog="podcastagent",
        description="Episode planner, masked guest tracker, show notes, approval-gated publish checklist. Never publishes.")
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("demo")
    sp = sub.add_parser("plan"); sp.add_argument("--title", required=True)
    sp.add_argument("--topic", default=""); sp.add_argument("--segment", action="append", default=[])
    sp.add_argument("--target-minutes", type=float, default=30)
    sp = sub.add_parser("show-notes"); sp.add_argument("--title", required=True)
    sp.add_argument("--file", default=None); sp.add_argument("--text", default=None)
    def store_cmd(name, with_id=False):
        sp = sub.add_parser(name); sp.add_argument("--store", default=DEFAULT_STORE)
        if with_id: sp.add_argument("id")
        return sp
    sp = store_cmd("guest-add"); sp.add_argument("--name", required=True)
    sp.add_argument("--email", default=None); sp.add_argument("--phone", default=None)
    sp.add_argument("--topic", default=None); sp.add_argument("--status", default="prospect")
    sp = store_cmd("guest-list"); sp.add_argument("--status", default=None)
    sp = store_cmd("guest-status", True); sp.add_argument("--status", required=True)
    sp = store_cmd("episode-add"); sp.add_argument("--title", required=True)
    sp.add_argument("--guest-id", default=None); sp.add_argument("--planned-for", default=None)
    sp = store_cmd("episode-check", True); sp.add_argument("--item", required=True)
    sp.add_argument("--undo", action="store_true")
    sp = store_cmd("episode-approve", True); sp.add_argument("--by", required=True)
    store_cmd("episode-ready", True)
    sp = store_cmd("episode-list"); sp.add_argument("--state", default=None)
    args = p.parse_args(argv)
    try:
        if args.cmd == "demo": out = _demo()
        elif args.cmd == "plan":
            out = plan_episode(args.title, args.topic, args.segment, args.target_minutes)
        elif args.cmd == "show-notes":
            text = Path(args.file).read_text(encoding="utf-8") if args.file else args.text
            if text is None:
                raise PodcastError("supply --file or --text with the outline/transcript")
            out = show_notes(args.title, text)
        else:
            s = Store(args.store)
            if args.cmd == "guest-add":
                out = s.guest_add(args.name, args.email, args.phone, args.topic, args.status)
            elif args.cmd == "guest-list": out = s.guest_list(args.status)
            elif args.cmd == "guest-status": out = s.guest_status(args.id, args.status)
            elif args.cmd == "episode-add":
                out = s.episode_add(args.title, args.guest_id, args.planned_for)
            elif args.cmd == "episode-check":
                out = s.episode_check(args.id, args.item, not args.undo)
            elif args.cmd == "episode-approve": out = s.episode_approve(args.id, args.by)
            elif args.cmd == "episode-ready": out = s.episode_ready(args.id)
            elif args.cmd == "episode-list": out = s.episode_list(args.state)
        print(json.dumps(out, indent=2, default=str)); return 0
    except (PodcastError, ValueError, OSError, json.JSONDecodeError) as e:
        print(f"error: {e}", file=sys.stderr); return 2

if __name__ == "__main__":
    raise SystemExit(main())
