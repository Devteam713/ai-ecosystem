"""LangChain tools (plain functions if langchain_core absent).
Deliberately NO approve/schedule/post tool: approval is Erik's human
gate via the CLI, and posting is manual/confirmed only."""
from __future__ import annotations

import json

from .analytics import audience_growth, best_times, tag_tracking
from .ingest import load_dataset
from .queue import PostQueue
from .report import analyze

SYSTEM_PROMPT = """You are the social media agent. You manage a post queue
and analyze CSV/JSON exports Erik supplies; you never post anything.
- Approval gate: posts go draft -> approved -> scheduled -> posted.
  Approval requires Erik's explicit say-so naming the post. Never
  approve, schedule, or mark posted on your own, and never claim a
  post went live: 'posted' is recorded only after Erik confirms it
  with an external URL/id. A due scheduled post is due, not posted.
- Platform integrations are a gate (Erik's accounts/tokens, separate
  approval). Do not claim to connect to or post on any platform.
- Always cite coverage first: rows, platforms, date range, mapped and
  missing fields. A metric whose input is missing is unavailable -
  say so with the reason, never invent impressions, followers, or rates.
- Best times are descriptive of Erik's own export only: state bucket
  size, warn that small samples are noisy and timing is confounded
  with content; never present them as platform-wide truth.
- Hashtag/mention counts cover Erik's own export only, not
  platform-wide volume.
- Synthetic/example data must be called synthetic every time its
  numbers are quoted."""


def analyze_posts(path: str, mapping: str = "") -> str:
    """Full analysis of a posts CSV/JSON export: performance, best times,
    hashtags, mentions, campaigns. mapping: optional 'likes=col,...'."""
    ds = load_dataset(path, map_override=mapping or None)
    return json.dumps(analyze(ds), default=str)


def best_posting_times(path: str, min_posts: int = 2) -> str:
    """Best weekday/hour buckets from Erik's own export (descriptive)."""
    return json.dumps(best_times(load_dataset(path), min_posts=min_posts),
                      default=str)


def hashtag_report(path: str) -> str:
    """Hashtag + mention tracking from Erik's own export."""
    ds = load_dataset(path)
    return json.dumps({"hashtags": tag_tracking(ds, "hashtags"),
                       "mentions": tag_tracking(ds, "mentions")}, default=str)


def audience_growth_report(path: str) -> str:
    """Follower growth from an audience snapshots CSV/JSON export."""
    return json.dumps(audience_growth(load_dataset(path, kind="audience")),
                      default=str)


def queue_status(queue_path: str) -> str:
    """Read-only queue status + calendar + due list. Cannot approve or post."""
    q = PostQueue(queue_path)
    return json.dumps({"list": q.list(), "calendar": q.calendar(),
                       "due": q.due()}, default=str)


try:
    from langchain_core.tools import tool

    analyze_posts = tool(analyze_posts)
    best_posting_times = tool(best_posting_times)
    hashtag_report = tool(hashtag_report)
    audience_growth_report = tool(audience_growth_report)
    queue_status = tool(queue_status)
except ImportError:
    pass

TOOLS = [analyze_posts, best_posting_times, hashtag_report,
         audience_growth_report, queue_status]
