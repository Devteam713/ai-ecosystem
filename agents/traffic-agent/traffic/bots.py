"""Bot-filter heuristics -- labeled as heuristics, never proof.

Signals: known bot/crawler/tool tokens in the user-agent, a missing
user-agent (only when the column exists), and request bursts from one
visitor/session (>= BURST_PER_MINUTE hits inside any 60-second window).
A flagged hit is "likely automated by heuristic", not a verdict: real
users share IPs/agents and well-behaved crawlers identify themselves.
Without a user_agent column the UA signals are unavailable, stated plainly.
"""
from __future__ import annotations

from collections import defaultdict

BOT_TOKENS = ("bot", "crawler", "spider", "headless", "curl/", "wget",
              "python-requests", "python-urllib", "go-http-client",
              "scrapy", "phantomjs", "selenium", "puppeteer", "lighthouse",
              "pingdom", "uptimerobot", "facebookexternalhit", "slackbot",
              "telegrambot", "discordbot", "semrush", "ahrefs", "mj12",
              "dotbot", "bytespider", "gptbot", "claudebot", "ccbot")
BURST_PER_MINUTE = 30


def ua_reasons(user_agent: str | None, column_present: bool) -> list[str]:
    if not column_present:
        return []
    if not user_agent:
        return ["missing_user_agent"]
    ua = user_agent.lower()
    return [f"ua_token:{t}" for t in BOT_TOKENS if t in ua]


def flag_rows(ds) -> list[list[str]]:
    """Per-row list of heuristic reasons (empty = not flagged)."""
    ua_present = "user_agent" in ds.mapping
    reasons = [ua_reasons(r.get("user_agent"), ua_present) for r in ds.rows]
    # Burst signal: same visitor (else session) hitting very fast.
    groups: dict[str, list[tuple]] = defaultdict(list)
    for i, r in enumerate(ds.rows):
        key = r.get("visitor_id") or r.get("session_id")
        if key and r.get("timestamp"):
            groups[key].append((r["timestamp"], i))
    for hits in groups.values():
        hits.sort()
        j = 0
        for k, (ts, i) in enumerate(hits):
            while (ts - hits[j][0]).total_seconds() > 60:
                j += 1
            if k - j + 1 >= BURST_PER_MINUTE:
                for _, idx in hits[j:k + 1]:
                    if "request_burst" not in reasons[idx]:
                        reasons[idx].append("request_burst")
    return reasons


def bot_report(ds) -> dict:
    reasons = flag_rows(ds)
    flagged = [i for i, r in enumerate(reasons) if r]
    by_reason: dict[str, int] = defaultdict(int)
    for r in reasons:
        for reason in r:
            by_reason[reason.split(":")[0]] += 1
    ua_present = "user_agent" in ds.mapping
    return {
        "available": True,
        "method": "heuristics only (UA tokens, missing UA, request bursts); "
                  "flagged != proven bot",
        "user_agent_signal": ("available" if ua_present else
                              "unavailable: no user_agent column"),
        "burst_threshold_per_minute": BURST_PER_MINUTE,
        "total_hits": ds.row_count,
        "flagged_hits": len(flagged),
        "flagged_pct": (round(len(flagged) / ds.row_count * 100, 2)
                        if ds.row_count else None),
        "by_reason": dict(sorted(by_reason.items(),
                                 key=lambda kv: -kv[1])),
        "note": "use --exclude-bots to recompute metrics without flagged "
                "hits; compare both, the filter itself can be wrong",
    }


def filtered_rows(ds) -> list[dict]:
    reasons = flag_rows(ds)
    return [r for r, why in zip(ds.rows, reasons) if not why]
