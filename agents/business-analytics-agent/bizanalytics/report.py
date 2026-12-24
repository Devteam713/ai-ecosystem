"""Full analysis assembly + Markdown rendering."""
from __future__ import annotations

from .anomalies import detect_anomalies
from .forecast import forecast_metric
from .funnel import funnel
from .ingest import Dataset
from .kpis import compute_kpis
from .segments import segment_breakdowns


def analyze(ds: Dataset) -> dict:
    return {
        "coverage": ds.coverage(),
        "kpis": compute_kpis(ds),
        "segments": segment_breakdowns(ds),
        "anomalies": detect_anomalies(ds),
        "forecast": forecast_metric(ds, "revenue", periods=3),
        "funnel": funnel(ds),
    }


def _fmt(v) -> str:
    if v is None:
        return "—"
    if isinstance(v, float):
        return f"{v:,.2f}"
    return str(v)


def _kpi_line(name: str, kpi) -> str:
    if isinstance(kpi, dict) and "available" in kpi:
        if not kpi["available"]:
            return f"| {name} | unavailable — {kpi.get('reason', '')} |"
        extra = ""
        if kpi.get("method"):
            extra = f" ({kpi['method']})"
        return f"| {name} | {_fmt(kpi['value'])}{extra} |"
    return f"| {name} | {_fmt(kpi)} |"


def render_markdown(report: dict) -> str:
    cov, kpis = report["coverage"], report["kpis"]
    lines = ["# Business analytics report", ""]
    if cov.get("synthetic_sample"):
        lines += ["> **SYNTHETIC SAMPLE DATA** — generated example data, "
                  "not real business records. Numbers below describe the "
                  "sample only.", ""]
    lines += [
        f"- Source: `{cov['source']}`",
        f"- Rows: {cov['rows']}",
        f"- Date range: {cov['date_range'] or 'unavailable (no dates)'}",
        f"- Mapped fields: {', '.join(cov['mapped_fields']) or 'none'}",
        f"- Missing fields: {', '.join(cov['missing_fields']) or 'none'}",
        f"- Unmapped columns: {', '.join(cov['unmapped_columns']) or 'none'}",
    ]
    if cov["parse_errors"]:
        lines.append(f"- Parse errors (values dropped): {cov['parse_errors']}")
    lines += ["", "## KPIs", "", "| KPI | Value |", "|---|---|"]
    for name in ("total_revenue", "total_cost", "gross_profit",
                 "gross_margin_pct", "avg_order_value", "total_quantity",
                 "unique_customers", "mom_growth_pct", "yoy_growth_pct",
                 "cac", "ltv", "ltv_cac_ratio", "churn_rate_pct",
                 "repeat_customer_rate_pct"):
        if name in kpis:
            lines.append(_kpi_line(name, kpis[name]))
    if kpis.get("revenue_by_month"):
        lines += ["", "### Revenue by month", "",
                  "| Month | Revenue | Transactions |", "|---|---|---|"]
        lines += [f"| {m['month']} | {_fmt(m['total'])} | "
                  f"{m['transactions']} |" for m in kpis["revenue_by_month"]]

    lines += ["", "## Segments"]
    for by, seg in report["segments"].items():
        lines += ["", f"### By {by}", ""]
        if not seg.get("available"):
            lines.append(f"Unavailable — {seg.get('reason', '')}")
            continue
        if seg.get("definition"):
            lines.append(f"_{seg['definition']}_")
            lines.append("")
        lines += ["| Segment | Revenue | Share % | Transactions |",
                  "|---|---|---|---|"]
        for s in seg["segments"]:
            name = s.get("segment", s.get("cohort"))
            lines.append(f"| {name} | {_fmt(s['revenue'])} | "
                         f"{_fmt(s.get('revenue_share_pct'))} | "
                         f"{s['transactions']} |")

    lines += ["", "## Anomalies", ""]
    for level in ("row_level", "monthly_totals"):
        a = report["anomalies"][level]
        if not a.get("available"):
            lines.append(f"- {level}: unavailable — {a.get('reason', '')}")
        elif a["anomalies"]:
            for x in a["anomalies"][:10]:
                lines.append(f"- {level}: {x['label']} = {_fmt(x['value'])} "
                             f"(z={x['z_score']}, flagged by "
                             f"{', '.join(x['flagged_by'])})")
            if a.get("anomalies_total", 0) > 10:
                lines.append(f"- {level}: ...and "
                             f"{a['anomalies_total'] - 10} more flagged "
                             f"(see JSON output)")
        else:
            lines.append(f"- {level}: none flagged "
                         f"({a['points_examined']} points examined)")
    lines.append(f"\n_{report['anomalies']['note']}_")

    lines += ["", "## Forecast (estimate)", ""]
    fc = report["forecast"]
    if not fc.get("available"):
        lines.append(f"Unavailable — {fc.get('reason', '')}")
    else:
        t = fc["trend"]
        lines += [f"Method: {fc['method']}. Trend {t['direction']}, "
                  f"slope {_fmt(t['slope_per_month'])}/month, "
                  f"R²={t['r_squared']}.", "",
                  "| Month | Linear regression (estimate) | "
                  "Moving average (estimate) |", "|---|---|---|"]
        lines += [f"| {p['month']} | {_fmt(p['linear_regression'])} | "
                  f"{_fmt(p['moving_average'])} |" for p in fc["forecast"]]
        lines.append(f"\n_{fc['limits']}_")

    lines += ["", "## Funnel", ""]
    fn = report["funnel"]
    if not fn.get("available"):
        lines.append(f"Unavailable — {fn.get('reason', '')}")
    else:
        lines += [f"Basis: {fn['basis']}. Overall conversion: "
                  f"{_fmt(fn['overall_conversion_pct'])}%.", "",
                  "| Stage | Count | Conv. from previous % | "
                  "Conv. from first % |", "|---|---|---|---|"]
        lines += [f"| {s['stage']} | {s['count']} | "
                  f"{_fmt(s['conversion_from_previous_pct'])} | "
                  f"{_fmt(s['conversion_from_first_pct'])} |"
                  for s in fn["stages"]]
    lines.append("")
    return "\n".join(lines)
