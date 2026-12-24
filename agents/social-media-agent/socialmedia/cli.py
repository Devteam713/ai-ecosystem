"""CLI: python3 -m socialmedia <command> ...

JSON on stdout except `report` (Markdown by default). Exit 0 ok
(unavailable metrics reported in-band), 2 usage/input/state error.
Nothing here posts to any platform."""
from __future__ import annotations

import argparse
import json
import tempfile
from pathlib import Path

from .analytics import (audience_growth, best_times, campaigns, performance,
                        tag_tracking)
from .ingest import IngestError, load_dataset
from .queue import PostQueue, QueueError
from .report import analyze, render_markdown

EXAMPLES = Path(__file__).resolve().parent.parent / "examples"
DEFAULT_QUEUE = "social-queue.json"


def _demo() -> dict:
    posts = load_dataset(EXAMPLES / "synthetic_posts.csv")
    audience = load_dataset(EXAMPLES / "synthetic_audience.csv",
                            kind="audience")
    # Exercise the gated queue in a temp file; examples are never mutated,
    # and 'posted' below is a labeled synthetic confirmation record.
    with tempfile.TemporaryDirectory() as tmp:
        q = PostQueue(Path(tmp) / "demo-queue.json")
        a = q.add("instagram", "Synthetic demo launch post #DemoLaunch",
                  campaign="launch", proposed_for="2026-12-28T09:00")
        b = q.add("x", "Synthetic demo draft, awaiting approval #Demo",
                  campaign="education")
        q.approve(a["id"], approved_by="Erik (synthetic demo)")
        q.schedule(a["id"])
        due = q.due(now="2026-12-28T10:00")
        q.confirm_posted(a["id"], confirmed_by="Erik (synthetic demo)",
                         external_id="SYNTHETIC-DEMO-ONLY")
        queue_demo = {"posts": q.list()["posts"],
                      "counts_by_state": q.list()["counts_by_state"],
                      "due_before_manual_confirmation": due["due_count"],
                      "draft_left_unapproved": b["id"],
                      "note": "synthetic queue walk-through; the "
                              "confirmation is a demo record, nothing "
                              "was posted anywhere"}
    report = analyze(posts, audience_ds=audience)
    perf = report["performance"]
    return {
        "demo": True,
        "data_label": "SYNTHETIC SAMPLE DATA - generated example, not "
                      "Erik's or any real account's records",
        "posts_file": "examples/synthetic_posts.csv",
        "rows": posts.row_count,
        "coverage": report["coverage"],
        "headline": {k: perf[k] for k in (
            "total_engagement", "avg_engagement_per_post",
            "engagement_rate_impressions_pct",
            "engagement_rate_reach_pct", "total_impressions")},
        "by_platform": perf["by_platform"],
        "top_posts_by_engagement": perf["top_posts_by_engagement"][:3],
        "best_times": {k: report["best_times"][k] for k in
                       ("by_weekday", "by_hour", "best_weekday_hour",
                        "method")},
        "hashtags_top": report["hashtags"]["tags"][:5],
        "mentions_top": report["mentions"]["tags"][:5],
        "campaigns": report["campaigns"]["by_campaign"],
        "audience_growth": report["audience"]["growth_by_platform"],
        "queue_demo": queue_demo,
        "posting_gate": report["posting_gate"],
    }


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(
        prog="socialmedia",
        description="Post queue with approval gate + analytics over "
                    "CSV/JSON exports. Never auto-posts.")
    sub = p.add_subparsers(dest="cmd", required=True)

    def file_cmd(name, help_text):
        sp = sub.add_parser(name, help=help_text)
        sp.add_argument("file", help="CSV or JSON export")
        sp.add_argument("--map", default=None,
                        help="explicit mapping, e.g. likes=like_count")
        return sp

    sp = file_cmd("analyze", "coverage + performance + best times + tags "
                             "+ campaigns (+ audience/queue if given)")
    sp.add_argument("--audience", default=None)
    sp.add_argument("--queue", default=None)
    file_cmd("performance", "engagement + rates + per-platform + top posts")
    sp = file_cmd("best-times", "best weekday/hour from own data")
    sp.add_argument("--min-posts", type=int, default=2)
    file_cmd("hashtags", "hashtag tracking (own export)")
    file_cmd("mentions", "mention tracking (own export)")
    sp = file_cmd("campaigns", "campaign breakdown")
    sp.add_argument("--queue", default=None)
    file_cmd("audience", "follower growth from audience snapshots export")
    sp = file_cmd("report", "full report as Markdown or JSON")
    sp.add_argument("--audience", default=None)
    sp.add_argument("--queue", default=None)
    sp.add_argument("--format", choices=["markdown", "json"],
                    default="markdown")
    sp.add_argument("--out", default=None)
    sub.add_parser("demo", help="run on labeled synthetic example data")

    def queue_cmd(name, help_text, with_id=False):
        sp = sub.add_parser(name, help=help_text)
        sp.add_argument("--queue", default=DEFAULT_QUEUE,
                        help=f"queue JSON file (default {DEFAULT_QUEUE})")
        if with_id:
            sp.add_argument("id", help="post id, e.g. post-0001")
        return sp

    sp = queue_cmd("queue-add", "add a DRAFT (approval is a separate gate)")
    sp.add_argument("--platform", required=True)
    sp.add_argument("--text", required=True)
    sp.add_argument("--campaign", default=None)
    sp.add_argument("--hashtags", default=None,
                    help="comma-separated, without #")
    sp.add_argument("--proposed-for", default=None,
                    help="proposed ISO datetime (not scheduled until "
                         "approved + scheduled)")
    sp = queue_cmd("queue-list", "list queue posts")
    sp.add_argument("--state", default=None,
                    choices=["draft", "approved", "scheduled", "posted",
                             "cancelled"])
    sp.add_argument("--platform", default=None)
    sp.add_argument("--campaign", default=None)
    sp = queue_cmd("queue-calendar", "calendar grouped by day")
    sp.add_argument("--from", dest="date_from", default=None)
    sp.add_argument("--to", dest="date_to", default=None)
    sp.add_argument("--platform", default=None)
    sp = queue_cmd("queue-due", "scheduled posts at/past their time "
                                "(listing only; nothing auto-posts)")
    sp.add_argument("--now", default=None, help="ISO datetime override")
    queue_cmd("queue-show", "show one post", with_id=True)
    sp = queue_cmd("queue-edit", "edit a draft", with_id=True)
    sp.add_argument("--text", default=None)
    sp.add_argument("--platform", default=None)
    sp.add_argument("--campaign", default=None)
    sp = queue_cmd("queue-tag", "set campaign tag (pre-posted)", with_id=True)
    sp.add_argument("--campaign", required=True)
    sp = queue_cmd("queue-approve", "APPROVAL GATE: draft -> approved",
                   with_id=True)
    sp.add_argument("--by", required=True, help="who approves (Erik)")
    sp.add_argument("--note", default="")
    queue_cmd("queue-revoke", "approved/scheduled -> draft", with_id=True)
    sp = queue_cmd("queue-schedule", "approved -> scheduled", with_id=True)
    sp.add_argument("--at", default=None, help="ISO datetime")
    queue_cmd("queue-unschedule", "scheduled -> approved", with_id=True)
    sp = queue_cmd("queue-confirm-posted",
                   "record a manually-posted post (never posts for you)",
                   with_id=True)
    sp.add_argument("--confirmed-by", required=True)
    sp.add_argument("--external-url", default=None)
    sp.add_argument("--external-id", default=None)
    sp.add_argument("--note", default="")
    sp = queue_cmd("queue-cancel", "cancel a pre-posted post", with_id=True)
    sp.add_argument("--note", default="")

    args = p.parse_args(argv)
    try:
        if args.cmd == "demo":
            out = _demo()
        elif args.cmd.startswith("queue-"):
            q = PostQueue(args.queue)
            if args.cmd == "queue-add":
                out = q.add(args.platform, args.text,
                            campaign=args.campaign,
                            hashtags=(args.hashtags.split(",")
                                      if args.hashtags else None),
                            proposed_for=args.proposed_for)
            elif args.cmd == "queue-list":
                out = q.list(state=args.state, platform=args.platform,
                             campaign=args.campaign)
            elif args.cmd == "queue-calendar":
                out = q.calendar(date_from=args.date_from,
                                 date_to=args.date_to,
                                 platform=args.platform)
            elif args.cmd == "queue-due":
                out = q.due(now=args.now)
            elif args.cmd == "queue-show":
                out = q.show(args.id)
            elif args.cmd == "queue-edit":
                out = q.edit(args.id, text=args.text,
                             platform=args.platform, campaign=args.campaign)
            elif args.cmd == "queue-tag":
                out = q.set_campaign(args.id, args.campaign)
            elif args.cmd == "queue-approve":
                out = q.approve(args.id, approved_by=args.by, note=args.note)
            elif args.cmd == "queue-revoke":
                out = q.revoke_approval(args.id)
            elif args.cmd == "queue-schedule":
                out = q.schedule(args.id, at=args.at)
            elif args.cmd == "queue-unschedule":
                out = q.unschedule(args.id)
            elif args.cmd == "queue-confirm-posted":
                out = q.confirm_posted(args.id,
                                       confirmed_by=args.confirmed_by,
                                       external_url=args.external_url,
                                       external_id=args.external_id,
                                       note=args.note)
            elif args.cmd == "queue-cancel":
                out = q.cancel(args.id, note=args.note)
            else:  # pragma: no cover
                p.error(f"unknown command {args.cmd}")
        elif args.cmd == "audience":
            out = audience_growth(load_dataset(
                args.file, kind="audience", map_override=args.map))
        else:
            ds = load_dataset(args.file, map_override=args.map)
            if args.cmd == "analyze" or args.cmd == "report":
                aud = (load_dataset(args.audience, kind="audience")
                       if getattr(args, "audience", None) else None)
                queue = (PostQueue(args.queue)
                         if getattr(args, "queue", None) else None)
                report = analyze(ds, audience_ds=aud, queue=queue)
                if args.cmd == "analyze":
                    out = report
                else:
                    text = (json.dumps(report, indent=2, default=str)
                            if args.format == "json"
                            else render_markdown(report))
                    if args.out:
                        Path(args.out).write_text(text, encoding="utf-8")
                        out = {"written": args.out, "format": args.format}
                    else:
                        print(text)
                        return 0
            elif args.cmd == "performance":
                out = performance(ds)
            elif args.cmd == "best-times":
                out = best_times(ds, min_posts=args.min_posts)
            elif args.cmd == "hashtags":
                out = tag_tracking(ds, "hashtags")
            elif args.cmd == "mentions":
                out = tag_tracking(ds, "mentions")
            elif args.cmd == "campaigns":
                queue = PostQueue(args.queue) if args.queue else None
                out = campaigns(ds, queue=queue)
            else:  # pragma: no cover
                p.error(f"unknown command {args.cmd}")
        print(json.dumps(out, indent=2, default=str))
        return 0
    except (IngestError, QueueError, ValueError, OSError) as e:
        print(f"error: {e}", file=__import__("sys").stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
