"""analyze() assembly + Markdown rendering. Coverage first."""
from __future__ import annotations

from .anomalies import daily_anomalies
from .attribution import attribution
from .bots import bot_report
from .funnel import funnel
from .metrics import compute_metrics, page_breakdowns, source_breakdowns
from .patterns import patterns


def analyze(ds, exclude_bots: bool = False, funnel_steps=None,
            top: int = 20) -> dict:
    return {
        "coverage": ds.coverage(),
        "metrics": compute_metrics(ds, exclude_bots=exclude_bots),
        "sources": source_breakdowns(ds, exclude_bots=exclude_bots, top=top),
        "pages": page_breakdowns(ds, exclude_bots=exclude_bots, top=top),
        "attribution": attribution(ds, exclude_bots=exclude_bots, top=top),
        "patterns": patterns(ds, exclude_bots=exclude_bots),
        "anomalies": daily_anomalies(ds, exclude_bots=exclude_bots),
        "bots": bot_report(ds),
        "funnel": funnel(ds, steps=funnel_steps, exclude_bots=exclude_bots),
    }


def _fmt(entry) -> str:
    if isinstance(entry, dict) and "available" in entry:
        if not entry["available"]:
            return f"unavailable ({entry.get('reason', '')})"
        return str(entry["value"])
    return str(entry)


def render_markdown(report: dict) -> str:
    cov, m = report["coverage"], report["metrics"]
    lines = ["# Web traffic report", ""]
    if cov.get("synthetic_sample"):
        lines += ["> **SYNTHETIC SAMPLE DATA** — generated example, not "
                  "real traffic.", ""]
    lines += ["## Coverage", "",
              f"- Source: `{cov['source']}` — {cov['rows']} hits",
              f"- Timestamp range: {cov['timestamp_range']}",
              f"- Mapped fields: {', '.join(cov['mapped_fields']) or 'none'}",
              f"- Missing fields: {', '.join(cov['missing_fields']) or 'none'}",
              f"- Parse errors: {cov['parse_errors'] or 'none'}",
              "- Web traffic from supplied logs only; no live feed "
              "(road traffic would be a separate connector).", "",
              "## Metrics", ""]
    for name in ("pageviews", "unique_visitors", "sessions",
                 "pages_per_session", "bounce_rate_pct",
                 "avg_session_duration_seconds", "converting_sessions",
                 "conversion_rate_pct"):
        lines.append(f"- {name}: {_fmt(m.get(name))}")
    if m.get("session_basis"):
        lines.append(f"- session basis: {m['session_basis']}")
    bots = report["bots"]
    lines += ["", "## Bot heuristics (labeled, not proof)", "",
              f"- Flagged hits: {bots['flagged_hits']}/{bots['total_hits']} "
              f"({bots['flagged_pct']}%) — {bots['by_reason']}",
              f"- User-agent signal: {bots['user_agent_signal']}"]
    src = report["sources"]
    lines += ["", "## Sources / mediums", ""]
    if src.get("available"):
        for e in src["by_source_medium"][:10]:
            lines.append(f"- {e['segment']}: {e['sessions']} sessions "
                         f"({e['share_pct']}%), bounce "
                         f"{e['bounce_rate_pct']}%, conversion "
                         f"{e['conversion_rate_pct']}")
    else:
        lines.append(f"- unavailable ({src.get('reason', '')})")
    pages = report["pages"]
    lines += ["", "## Top pages", ""]
    if pages.get("available"):
        for e in pages["top_pages"][:10]:
            lines.append(f"- {e['page']}: {e['count']} ({e['share_pct']}%)")
        lines += ["", "Top referrers: " + (
            ", ".join(f"{r['referrer_domain']} ({r['hits']})"
                      for r in pages["top_referrers"][:10])
            or "none in log")]
    else:
        lines.append(f"- unavailable ({pages.get('reason', '')})")
    attr = report["attribution"]
    lines += ["", "## Attribution (first vs last touch)", ""]
    if attr.get("available") and attr.get("converting_units"):
        lines.append(f"- Converting {attr['unit']}s: "
                     f"{attr['converting_units']}")
        lines.append("- First-touch: " + ", ".join(
            f"{e['segment']} {e['conversions']} ({e['share_pct']}%)"
            for e in attr["first_touch_source_medium"][:5]))
        lines.append("- Last-touch: " + ", ".join(
            f"{e['segment']} {e['conversions']} ({e['share_pct']}%)"
            for e in attr["last_touch_source_medium"][:5]))
        lines.append(f"- Caveat: {attr['caveat']}")
    else:
        lines.append("- unavailable / no conversions: "
                     + str(attr.get("reason") or attr.get("note", "")))
    pat = report["patterns"]
    lines += ["", "## Patterns", ""]
    if pat.get("available"):
        lines.append(f"- Peak hour (as logged): {pat['peak_hour']['hour']}:00 "
                     f"({pat['peak_hour']['hits']} hits, "
                     f"{pat['peak_hour']['share_pct']}%)")
        lines.append("- By weekday: " + ", ".join(
            f"{d['weekday'][:3]} {d['hits']}" for d in pat["by_weekday"]))
    else:
        lines.append(f"- unavailable ({pat.get('reason', '')})")
    an = report["anomalies"]
    lines += ["", "## Daily anomalies (spikes/drops)", ""]
    if an.get("available"):
        lines.append(f"- Mean {an['mean_daily_hits']} hits/day over "
                     f"{an['days']} days")
        if an["anomalies"]:
            for a in an["anomalies"]:
                lines.append(f"- {a['date']}: {a['hits']:.0f} hits "
                             f"({a['direction']}, z={a['z_score']}, "
                             f"{', '.join(a['flagged_by'])})")
        else:
            lines.append("- none flagged")
    else:
        lines.append(f"- unavailable ({an.get('reason', '')})")
    fn = report["funnel"]
    lines += ["", "## Funnel", ""]
    if fn.get("available"):
        for s in fn["stages"]:
            lines.append(f"- {s['step']}: {s['sessions']} sessions "
                         f"(step {s['step_conversion_pct']}%, overall "
                         f"{s['overall_pct_of_first']}%)")
    else:
        lines.append(f"- unavailable ({fn.get('reason', '')})")
    lines.append("")
    return "\n".join(lines)
