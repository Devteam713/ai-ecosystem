"""Full CFO analysis assembly + Markdown rendering."""
from __future__ import annotations

from .alerts import alerts
from .forecast import forecast_13_week
from .ingest import Dataset
from .runway import burn_and_runway
from .statements import balance_sheet, cash_flow, profit_and_loss
from .unit_economics import break_even, unit_economics
from .variance import budget_variance


def analyze(ds: Dataset, budget_ds: Dataset | None = None,
            window: int = 3, assume_zero_optional: bool = False) -> dict:
    try:
        forecast = forecast_13_week(ds, window=window)
    except ValueError as e:
        forecast = {"available": False, "reason": str(e)}
    return {
        "coverage": ds.coverage(),
        "profit_and_loss": profit_and_loss(ds, assume_zero_optional),
        "balance_sheet": balance_sheet(ds),
        "cash_flow": cash_flow(ds),
        "burn_and_runway": burn_and_runway(
            ds, window=window, assume_zero_optional=assume_zero_optional),
        "budget_variance": budget_variance(ds, budget_ds),
        "unit_economics": unit_economics(ds),
        "break_even": break_even(ds),
        "forecast_13_week": forecast,
        "alerts": alerts(ds, window=window,
                         assume_zero_optional=assume_zero_optional),
    }


def _fmt(v) -> str:
    if v is None:
        return "unavailable"
    if isinstance(v, dict):
        return _fmt(v["value"]) if v.get("available") else \
            f"unavailable ({v.get('reason', 'missing inputs')})"
    if isinstance(v, float):
        return f"{v:,.2f}"
    return str(v)


def render_markdown(report: dict) -> str:
    cov = report["coverage"]
    lines = ["# CFO Finance Report", ""]
    if cov.get("synthetic_sample"):
        lines += ["> **SYNTHETIC SAMPLE DATA** - generated example, not "
                  "real company records. Every number below describes "
                  "the sample only.", ""]
    lines += [
        "## Coverage",
        f"- Shape: {cov['shape']}; source rows: {cov['source_rows']}; "
        f"periods: {cov['periods']} ({cov['period_range']})",
        f"- Fields present: {', '.join(cov['fields_present']) or 'none'}",
        f"- Fields missing: {', '.join(cov['fields_missing']) or 'none'}",
        "",
        "## Profit & loss (totals over reported periods)",
    ]
    t = report["profit_and_loss"]["totals"]
    for f in ("revenue", "cogs", "gross_profit", "opex",
              "operating_income", "net_income"):
        lines.append(f"- {f}: {_fmt(t.get(f))}")
    lines.append(f"- gross_margin_pct: {_fmt(t.get('gross_margin_pct'))}")
    bs = report["balance_sheet"]
    lines += ["", "## Balance sheet (latest)"]
    if bs.get("available"):
        for f in ("period", "cash", "current_assets", "total_assets",
                  "current_liabilities", "total_liabilities", "equity",
                  "working_capital", "current_ratio", "debt_to_equity"):
            lines.append(f"- {f}: {_fmt(bs.get(f))}")
        lines.append("- accounting identity difference: "
                     + _fmt(bs["accounting_identity_difference"]))
    else:
        lines.append(f"- unavailable ({bs.get('reason')})")
    cf = report["cash_flow"]["totals"]
    lines += ["", "## Cash flow (totals)"]
    for f in ("operating_cash_flow", "investing_cash_flow",
              "financing_cash_flow", "capex", "free_cash_flow"):
        lines.append(f"- {f}: {_fmt(cf.get(f))}")
    rw = report["burn_and_runway"]
    lines += ["", f"## Burn & runway (trailing {rw['window_months']} months)",
              f"- latest cash: {_fmt(rw['latest_cash'])}",
              f"- monthly net cash burn: {_fmt(rw['monthly_net_cash_burn'])}",
              f"- monthly operating burn: "
              f"{_fmt(rw['monthly_operating_burn'])}",
              f"- runway months (net cash): "
              f"{_fmt(rw['runway_months_net_cash'])}",
              f"- runway months (operating): "
              f"{_fmt(rw['runway_months_operating'])}",
              f"- {rw['caveat']}"]
    var = report["budget_variance"]
    lines += ["", "## Budget vs actual (totals)"]
    if var.get("available"):
        for f, tot in var["totals"].items():
            lines.append(
                f"- {f}: actual {_fmt(tot['actual'])} vs budget "
                f"{_fmt(tot['budget'])} "
                f"({tot['variance_pct']}%, "
                f"{'favorable' if tot['favorable'] else 'unfavorable' if tot['favorable'] is False else 'on budget'})")
    else:
        lines.append(f"- unavailable ({var.get('reason')})")
    ue = report["unit_economics"]
    lines += ["", "## Unit economics"]
    for f in ("revenue_per_unit", "gross_profit_per_unit", "cac",
              "ltv_gross_profit", "ltv_cac_ratio"):
        lines.append(f"- {f}: {_fmt(ue[f])}")
    be = report["break_even"]
    lines += ["", "## Break-even"]
    if be.get("available") and be.get("break_even_units") is not None:
        lines += [f"- period: {be['period']}",
                  f"- contribution per unit: "
                  f"{_fmt(be['contribution_per_unit'])} "
                  f"({be['contribution_method']})",
                  f"- break-even units: {be['break_even_units']}",
                  f"- break-even revenue: {_fmt(be['break_even_revenue'])}",
                  f"- margin of safety %: "
                  f"{be.get('margin_of_safety_pct', 'unavailable')}"]
    else:
        lines.append(f"- unavailable ({be.get('reason')})")
    fc = report["forecast_13_week"]
    lines += ["", "## 13-week cash forecast (estimate)"]
    if fc.get("estimate"):
        lines += [f"- assumption: {a}" for a in fc["assumptions"]]
        lines += [f"- ending cash week 13: {_fmt(fc['ending_cash_week_13'])}",
                  f"- minimum cash: {_fmt(fc['minimum_cash']['ending_cash'])}"
                  f" (week {fc['minimum_cash']['week']})",
                  f"- first negative week: {fc['first_negative_week']}"]
    else:
        lines.append(f"- unavailable ({fc.get('reason')})")
    al = report["alerts"]
    lines += ["", f"## Alerts ({al['alert_count']})"]
    if al["alerts"]:
        for a in al["alerts"]:
            lines.append(f"- [{a['severity']}] {a['code']}: {a['message']}")
    else:
        lines.append("- none triggered at the stated thresholds")
    for c in al["checks_not_run"]:
        lines.append(f"- check not run: {c['check']} ({c['reason']})")
    lines.append("")
    return "\n".join(lines)
