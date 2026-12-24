"""CLI: python3 -m newsletteragent <command> ... JSON stdout, exit 0/2.
Never sends; sent is always false."""
from __future__ import annotations
import argparse, json, sys, tempfile
from pathlib import Path
from .core import (NewsletterError, Store, build_issue, list_hygiene, load_csv,
                   subscriber_analytics)

EXAMPLES = Path(__file__).resolve().parent.parent / "examples"
DEFAULT_STORE = "newsletter-store.json"

def _sections(args):
    if getattr(args, "sections_file", None):
        data = json.loads(Path(args.sections_file).read_text(encoding="utf-8"))
        return data["sections"] if isinstance(data, dict) else data
    return args.section or []

def _demo():
    analytics = subscriber_analytics(load_csv(EXAMPLES / "synthetic_snapshots.csv"))
    hygiene = list_hygiene(load_csv(EXAMPLES / "synthetic_subscribers.csv"),
                           as_of="2026-12-24")
    with tempfile.TemporaryDirectory() as tmp:
        s = Store(Path(tmp) / "store.json")
        issue = s.issue_add("Synthetic demo issue", [
            {"heading": "Synthetic lead", "body": "Synthetic demo body text for the lead section with a link https://example.invalid/demo"},
            {"heading": "Synthetic tips", "body": "Synthetic tips body text here"}])
        s.issue_approve(issue["id"], approved_by="Erik (synthetic demo)")
        ready = s.issue_ready(issue["id"])
    return {"demo": True,
            "data_label": "SYNTHETIC SAMPLE DATA - generated example, not Erik's records",
            "analytics": analytics, "hygiene": hygiene, "issue": ready, "sent": False}

def main(argv=None):
    p = argparse.ArgumentParser(prog="newsletteragent",
        description="Issue builder, subscriber analytics, hygiene, approval-gated send queue. Never sends.")
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("demo")
    def issue_args(sp):
        sp.add_argument("--subject", required=True)
        sp.add_argument("--section", action="append", default=[],
                        help="'Heading: body text' (repeatable)")
        sp.add_argument("--sections-file", default=None, help="JSON list or {sections:[...]}")
        sp.add_argument("--preheader", default="")
    issue_args(sub.add_parser("build-issue"))
    sp = sub.add_parser("analytics"); sp.add_argument("file")
    sp = sub.add_parser("hygiene"); sp.add_argument("file")
    sp.add_argument("--as-of", default=None); sp.add_argument("--inactive-days", type=int, default=180)
    def store_cmd(name, with_id=False):
        sp = sub.add_parser(name); sp.add_argument("--store", default=DEFAULT_STORE)
        if with_id: sp.add_argument("id")
        return sp
    issue_args(store_cmd("issue-add"))
    sp = store_cmd("issue-approve", True); sp.add_argument("--by", required=True)
    store_cmd("issue-ready", True)
    sp = store_cmd("issue-list"); sp.add_argument("--state", default=None)
    args = p.parse_args(argv)
    try:
        if args.cmd == "demo": out = _demo()
        elif args.cmd == "build-issue":
            out = build_issue(args.subject, _sections(args), args.preheader)
        elif args.cmd == "analytics": out = subscriber_analytics(load_csv(args.file))
        elif args.cmd == "hygiene":
            out = list_hygiene(load_csv(args.file), as_of=args.as_of,
                               inactive_days=args.inactive_days)
        else:
            s = Store(args.store)
            if args.cmd == "issue-add":
                out = s.issue_add(args.subject, _sections(args), args.preheader)
            elif args.cmd == "issue-approve": out = s.issue_approve(args.id, args.by)
            elif args.cmd == "issue-ready": out = s.issue_ready(args.id)
            elif args.cmd == "issue-list": out = s.issue_list(args.state)
        print(json.dumps(out, indent=2, default=str)); return 0
    except (NewsletterError, ValueError, OSError, json.JSONDecodeError) as e:
        print(f"error: {e}", file=sys.stderr); return 2

if __name__ == "__main__":
    raise SystemExit(main())
