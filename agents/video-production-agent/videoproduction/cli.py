"""CLI: python3 -m videoproduction <command> ... JSON stdout, exit 0/2.
Never uploads; published is always false."""
from __future__ import annotations
import argparse, json, sys, tempfile
from pathlib import Path
from .core import Store, VideoError, build_script

DEFAULT_STORE = "video-store.json"

def _demo():
    script = build_script(
        "Synthetic demo: three launch mistakes",
        hook="Stop making these three launch mistakes today",
        sections=["Mistake one: shipping without a checklist hurts every launch",
                  "Mistake two: skipping captions loses most silent viewers",
                  "Mistake three: no call to action wastes the whole video"],
        call_to_action="Subscribe for the synthetic demo series")
    with tempfile.TemporaryDirectory() as tmp:
        s = Store(Path(tmp) / "store.json")
        run = s.checklist_create("Synthetic demo video")
        s.checklist_check(run["id"], "pre_production", "script_locked")
        run = s.checklist_check(run["id"], "pre_production", "shot_list_ready")
        v = s.queue_add("Synthetic demo video", platform="youtube",
                        planned_for="2026-12-28")
        s.queue_approve(v["id"], approved_by="Erik (synthetic demo)")
        ready = s.queue_ready(v["id"])
        asset = s.asset_add("synthetic-thumbnail.png", "thumbnail",
                            rights="synthetic demo asset")
        queue = s.queue_list()
    return {"demo": True,
            "data_label": "SYNTHETIC SAMPLE DATA - generated example, not Erik's records",
            "script": script, "checklist_run": run, "publish_queue_item": ready,
            "queue": queue, "asset": asset, "published": False}

def main(argv=None):
    p = argparse.ArgumentParser(prog="videoproduction",
        description="Script/shot-list, checklists, approval-gated publish queue, assets. Never uploads.")
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("demo")
    sp = sub.add_parser("script"); sp.add_argument("--title", required=True)
    sp.add_argument("--hook", default=""); sp.add_argument("--section", action="append", default=[])
    sp.add_argument("--cta", default="")
    def store_cmd(name, with_id=False):
        sp = sub.add_parser(name); sp.add_argument("--store", default=DEFAULT_STORE)
        if with_id: sp.add_argument("id")
        return sp
    sp = store_cmd("checklist-create"); sp.add_argument("--title", required=True)
    sp = store_cmd("checklist-check", True); sp.add_argument("--stage", required=True)
    sp.add_argument("--item", required=True); sp.add_argument("--undo", action="store_true")
    store_cmd("checklist-list")
    sp = store_cmd("queue-add"); sp.add_argument("--title", required=True)
    sp.add_argument("--platform", default=None); sp.add_argument("--planned-for", default=None)
    sp = store_cmd("queue-approve", True); sp.add_argument("--by", required=True)
    store_cmd("queue-ready", True)
    sp = store_cmd("queue-list"); sp.add_argument("--state", default=None)
    sp = store_cmd("asset-add"); sp.add_argument("--name", required=True)
    sp.add_argument("--type", required=True); sp.add_argument("--location", default=None)
    sp.add_argument("--checksum", default=None); sp.add_argument("--rights", default=None)
    sp = store_cmd("asset-list"); sp.add_argument("--type", default=None)
    args = p.parse_args(argv)
    try:
        if args.cmd == "demo": out = _demo()
        elif args.cmd == "script":
            out = build_script(args.title, args.hook, args.section, args.cta)
        else:
            s = Store(args.store)
            if args.cmd == "checklist-create": out = s.checklist_create(args.title)
            elif args.cmd == "checklist-check":
                out = s.checklist_check(args.id, args.stage, args.item, not args.undo)
            elif args.cmd == "checklist-list": out = s.checklist_list()
            elif args.cmd == "queue-add":
                out = s.queue_add(args.title, args.platform, args.planned_for)
            elif args.cmd == "queue-approve": out = s.queue_approve(args.id, args.by)
            elif args.cmd == "queue-ready": out = s.queue_ready(args.id)
            elif args.cmd == "queue-list": out = s.queue_list(args.state)
            elif args.cmd == "asset-add":
                out = s.asset_add(args.name, args.type, args.location,
                                  args.checksum, args.rights)
            elif args.cmd == "asset-list": out = s.asset_list(args.type)
        print(json.dumps(out, indent=2, default=str)); return 0
    except (VideoError, ValueError, OSError, json.JSONDecodeError) as e:
        print(f"error: {e}", file=sys.stderr); return 2

if __name__ == "__main__":
    raise SystemExit(main())
