"""analyze() assembly + Markdown rendering."""
from __future__ import annotations

from datetime import date

from .core import (activity_summary, conversion, deal_velocity, followups,
                   pipeline, score_leads, stale_deals, weighted_forecast)


def analyze(ds, as_of: date, activities=None, stale_days=14) -> dict:
    return {
        "coverage": ds.coverage(),
        "as_of": as_of.isoformat(),
        "pipeline": pipeline(ds.deals, as_of),
        "weighted_forecast": weighted_forecast(ds.deals),
        "deal_velocity": deal_velocity(ds.deals),
        "top_scored_open_leads": score_leads(ds.deals, as_of)["leads"][:10],
        "followups": followups(ds.deals, as_of),
        "stale": stale_deals(ds.deals, as_of, stale_days=stale_days),
        "conversion": conversion(ds.deals),
        "activity_log": activity_summary(ds.deals, activities),
    }


def _fmt(v):
    return "unavailable" if v is None else f"{v:,.2f}" if isinstance(
        v, (int, float)) else str(v)


def render_markdown(rep: dict) -> str:
    cov = rep["coverage"]
    fc = rep["weighted_forecast"]
    vel = rep["deal_velocity"]
    lines = [
        "# Sales CRM report",
        "",
        f"**Data:** {cov['data_label']} · {cov['rows']} deals · "
        f"as of {rep['as_of']}",
        f"**Missing fields:** {', '.join(cov['missing_fields']) or 'none'}",
        "",
        "## Pipeline",
        "",
        "| Stage | Deals | Value | Weighted |",
        "|---|---|---|---|",
    ]
    for stage, s in rep["pipeline"]["stages"].items():
        lines.append(f"| {stage} | {s['deals']} | {_fmt(s['value'])} | "
                     f"{_fmt(s['weighted_value'])} |")
    lines += ["", "## Forecast & velocity", ""]
    if isinstance(fc.get("weighted_forecast"), dict):
        lines.append(f"- Weighted forecast: unavailable — "
                     f"{fc['weighted_forecast']['reason']}")
    else:
        lines.append(f"- Weighted forecast (estimate): "
                     f"{_fmt(fc['weighted_forecast'])} of "
                     f"{_fmt(fc['unweighted_open_pipeline'])} unweighted "
                     f"open pipeline")
        lines.append(f"- Method: {fc['method']}")
    for name in ("win_rate_pct", "avg_sales_cycle_days",
                 "pipeline_velocity_per_day"):
        m = vel[name]
        if m.get("available"):
            lines.append(f"- {name}: {_fmt(m['value'])}")
        else:
            lines.append(f"- {name}: unavailable — {m['reason']}")
    lines += ["", "## Top scored open leads", ""]
    for lead in rep["top_scored_open_leads"][:5]:
        lines.append(f"- {lead['id']} {lead.get('company') or ''} — "
                     f"score {lead['score']} ({lead['grade']}/"
                     f"{lead['temperature']}), stage {lead['stage']}, "
                     f"value {_fmt(lead['value'])}")
    lines += ["", "## Follow-ups due", ""]
    if rep["followups"]["due_now"]:
        for f in rep["followups"]["due_now"]:
            lines.append(f"- {f['id']} {f.get('company') or ''} — due "
                         f"{f['next_follow_up_date']} "
                         f"({f['days_overdue']}d overdue), "
                         f"value {_fmt(f['value'])}")
    else:
        lines.append("- None due as of this date.")
    lines += ["", f"## Stale deals ({rep['stale']['stale_count']})", ""]
    for s in rep["stale"]["stale"][:10]:
        lines.append(f"- {s['id']} {s.get('company') or ''} — "
                     + "; ".join(s["reasons"]))
    lines += ["", "## Conversion by source", "",
              "| Source | Deals | Won | Lost | Win rate (closed) |",
              "|---|---|---|---|---|"]
    for src, s in rep["conversion"]["by_source"].items():
        wr = (f"{s['win_rate_closed_pct']}%" if
              s["win_rate_closed_pct"] is not None else "unavailable")
        lines.append(f"| {src} | {s['deals']} | {s['won']} | {s['lost']} "
                     f"| {wr} |")
    lines += ["", f"_{rep['conversion']['method']}_", ""]
    return "\n".join(lines)
