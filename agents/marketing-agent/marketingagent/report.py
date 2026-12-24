"""Assemble the full analysis + render Markdown."""
from __future__ import annotations

from .budget import recommend_budget
from .funnel import funnel_report
from .ingest import Dataset
from .metrics import campaign_summary


def analyze(ds: Dataset, budget: float | None = None) -> dict:
    """Campaign summary + funnel (+ budget model when a budget is given)."""
    result = campaign_summary(ds)
    result["funnel"] = funnel_report(ds)
    if budget is not None:
        result["budget_recommendation"] = recommend_budget(ds, budget)
    else:
        result["budget_recommendation"] = {
            "available": False,
            "reason": "no budget supplied; pass --budget <amount> to the "
                      "budget/analyze/report commands"}
    return result


def _fmt(metric: dict) -> str:
    if not metric.get("available"):
        return f"unavailable ({metric.get('reason', 'missing input')})"
    return f"{metric['value']:,}"


def render_markdown(report: dict) -> str:
    cov = report["coverage"]
    lines = ["# Marketing report", ""]
    if cov.get("synthetic_sample"):
        lines += ["> **SYNTHETIC SAMPLE DATA** — generated example, not "
                  "real campaign records.", ""]
    dr = cov.get("date_range") or {}
    lines += [
        "## Coverage",
        f"- Source: `{cov['source']}` — {cov['rows']} rows"
        + (f", {dr.get('min')} to {dr.get('max')}" if dr else ""),
        f"- Mapped fields: {', '.join(cov['mapped_fields']) or 'none'}",
        f"- Missing fields: {', '.join(cov['missing_fields']) or 'none'}",
        "",
        "## Totals",
    ]
    for k, v in report["totals"].items():
        lines.append(f"- {k}: {v if v is not None else 'unavailable'}")
    lines += ["", "## Overall efficiency"]
    for k, m in report["overall_metrics"].items():
        lines.append(f"- {k}: {_fmt(m)}")

    by_channel = report["by_channel"]
    lines += ["", "## By channel"]
    if not by_channel.get("available"):
        lines.append(f"Unavailable: {by_channel.get('reason')}")
    else:
        lines += ["| channel | spend | share % | CTR % | CPC | CPA | CAC "
                  "| ROAS |",
                  "|---|---|---|---|---|---|---|---|"]
        for name, e in by_channel["groups"].items():
            m = e["metrics"]
            lines.append(
                f"| {name} | {e['totals'].get('spend')} "
                f"| {e.get('spend_share_pct')} "
                f"| {_fmt(m['ctr_pct'])} | {_fmt(m['cpc'])} "
                f"| {_fmt(m['cpa'])} | {_fmt(m['cac'])} "
                f"| {_fmt(m['roas'])} |")

    funnel = report["funnel"]
    lines += ["", "## Funnel"]
    if not funnel.get("available"):
        lines.append(f"Unavailable: {funnel.get('reason')}")
    else:
        lines.append(f"Basis: {funnel['basis']}. Overall conversion: "
                     f"{funnel['overall_conversion_pct']}%")
        for s in funnel["stages"]:
            lines.append(
                f"- {s['stage']}: {s['count']:,} "
                f"(from previous: "
                f"{s['conversion_from_previous_pct']}%, from first: "
                f"{s['conversion_from_first_pct']}%)")

    budget = report["budget_recommendation"]
    lines += ["", "## Budget allocation (model estimate)"]
    if not budget.get("available"):
        lines.append(f"Unavailable: {budget.get('reason')}")
    else:
        lines.append(f"Model: {budget['model']}. Outcome: "
                     f"{budget['outcome']}; "
                     f"{budget['marginal_return_definition']}. "
                     f"Budget: {budget['budget']:,}.")
        for name, c in budget["channels"].items():
            if c.get("excluded"):
                lines.append(f"- {name}: excluded ({c['reason']})")
            else:
                lines.append(
                    f"- {name}: observed {c['observed_spend']:,} "
                    f"({c['observed_spend_share_pct']}%) -> recommended "
                    f"{c['recommended_spend']:,} "
                    f"({c['recommended_share_pct']}%); marginal return "
                    f"{c['marginal_return_at_observed_spend']} -> "
                    f"{c['marginal_return_at_recommended_spend']}; "
                    f"elasticity b={c['elasticity_b']} "
                    f"({c['elasticity_source']})")
        for caveat in budget["caveats"]:
            lines.append(f"- Caveat: {caveat}")

    warnings = report.get("data_quality_warnings") or []
    if warnings:
        lines += ["", "## Data quality warnings"]
        lines += [f"- {w}" for w in warnings]
    lines.append("")
    return "\n".join(lines)
