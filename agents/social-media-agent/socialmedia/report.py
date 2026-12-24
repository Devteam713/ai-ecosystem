"""Assemble analyze() + Markdown report."""
from __future__ import annotations

from .analytics import (audience_growth, best_times, campaigns, performance,
                        tag_tracking)


def analyze(ds, audience_ds=None, queue=None) -> dict:
    out = {
        "coverage": ds.coverage(),
        "performance": performance(ds),
        "best_times": best_times(ds),
        "hashtags": tag_tracking(ds, "hashtags"),
        "mentions": tag_tracking(ds, "mentions"),
        "campaigns": campaigns(ds, queue=queue),
        "audience": (audience_growth(audience_ds) if audience_ds is not None
                     else {"value": None, "available": False,
                           "reason": "no audience export supplied "
                                     "(--audience file); follower growth "
                                     "is not fetched from platforms"}),
        "queue": (queue.list() if queue is not None
                  else {"value": None, "available": False,
                        "reason": "no queue file supplied (--queue file)"}),
        "posting_gate": "This agent never posts. Drafts need Erik's "
                        "explicit approval, then scheduling, then manual "
                        "posting + confirm-posted with an external "
                        "URL/id. Platform integrations require Erik's "
                        "own accounts/tokens and separate approval.",
    }
    return out


def _fmt(v):
    if isinstance(v, dict) and "available" in v:
        return str(v["value"]) if v["available"] else f"unavailable ({v['reason']})"
    return str(v)


def render_markdown(report: dict) -> str:
    cov = report["coverage"]
    perf = report["performance"]
    lines = ["# Social Media Report", ""]
    if cov["synthetic"]:
        lines += ["> **SYNTHETIC SAMPLE DATA** — generated example, not "
                  "real account records.", ""]
    lines += [
        f"- Rows: {cov['rows']}  Platforms: {', '.join(cov['platforms']) or 'unavailable'}",
        f"- Date range: {cov['date_range']}",
        f"- Mapped: {', '.join(cov['mapped_fields'])}",
        f"- Missing (unavailable, never invented): "
        f"{', '.join(cov['missing_fields']) or 'none'}",
        "", "## Performance",
        f"- Total engagement: {_fmt(perf['total_engagement'])}",
        f"- Avg engagement/post: {_fmt(perf.get('avg_engagement_per_post', 'unavailable'))}",
        f"- Engagement rate (impressions): "
        f"{_fmt(perf['engagement_rate_impressions_pct'])}%",
        f"- Engagement rate (reach): "
        f"{_fmt(perf['engagement_rate_reach_pct'])}%",
        f"- Definition: {perf['engagement_definition']}",
        "", "## Best times (own data, descriptive only)",
    ]
    bt = report["best_times"]
    for key in ("by_weekday", "by_hour"):
        section = bt[key]
        if isinstance(section, dict) and section.get("ranked"):
            top = section["ranked"][0]
            lines.append(f"- {key}: {top['bucket']} "
                         f"(posts={top['posts']}, avg ER="
                         f"{top['avg_engagement_rate_impressions_pct']}, "
                         f"avg engagement={top['avg_engagement']})")
        else:
            lines.append(f"- {key}: {_fmt(section) if isinstance(section, dict) else section}")
    lines += ["", "## Hashtags (own export only)"]
    tags = report["hashtags"].get("tags")
    if isinstance(tags, list) and tags:
        for t in tags[:10]:
            lines.append(f"- #{t['tag']}: {t['posts']} posts, "
                         f"avg engagement {t['avg_engagement']}")
    else:
        lines.append(f"- {_fmt(tags) if isinstance(tags, dict) else 'none found'}")
    lines += ["", "## Campaigns"]
    by_c = report["campaigns"]["by_campaign"]
    if isinstance(by_c, dict) and by_c and "available" not in by_c:
        for name, s in by_c.items():
            lines.append(f"- {name}: {s['posts']} posts, "
                         f"total engagement {s['total_engagement']}")
    else:
        lines.append(f"- {_fmt(by_c)}")
    lines += ["", "## Audience growth"]
    aud = report["audience"]
    growth = aud.get("growth_by_platform") if isinstance(aud, dict) else None
    if growth:
        for platform, g in growth.items():
            if g.get("available"):
                v = g["value"]
                lines.append(f"- {platform}: {v['followers_start']} -> "
                             f"{v['followers_end']} ({v['net_change']:+}, "
                             f"{v['pct_change']}%) {v['from']}..{v['to']}")
            else:
                lines.append(f"- {platform}: {_fmt(g)}")
    else:
        lines.append(f"- {_fmt(aud.get('growth', aud))}")
    lines += ["", "## Queue / approval gate", f"- {report['posting_gate']}"]
    q = report["queue"]
    if isinstance(q, dict) and "counts_by_state" in q:
        lines.append(f"- Queue counts by state: {q['counts_by_state']}")
    else:
        lines.append(f"- {_fmt(q)}")
    lines.append("")
    return "\n".join(lines)
