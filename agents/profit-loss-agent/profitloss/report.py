"""Full P&L report assembly + Markdown rendering."""
from __future__ import annotations

from .breakdown import breakdown
from .breakeven import break_even
from .compare import compare_periods
from .ingest import Dataset
from .statement import build_statement


def analyze(ds: Dataset, period: str | None = None, basis: str = "all",
            category_overrides: dict[str, str] | None = None,
            expenses_negative: bool = False) -> dict:
    kwargs = dict(basis=basis, category_overrides=category_overrides,
                  expenses_negative=expenses_negative)
    return {
        "coverage": ds.coverage(),
        "statement": build_statement(ds, period=period, **kwargs),
        "comparison": compare_periods(ds, **kwargs),
        "breakdown_by_product": breakdown(ds, by="product",
                                          period=period, **kwargs),
        "breakdown_by_channel": breakdown(ds, by="channel",
                                          period=period, **kwargs),
        "break_even_derived": break_even(ds=ds, period=period, **kwargs),
    }


def _fmt(v) -> str:
    if v is None:
        return "—"
    if isinstance(v, float):
        return f"{v:,.2f}"
    return str(v)


def _margin(m: dict) -> str:
    return (f"{_fmt(m['value'])}%" if m.get("available")
            else f"unavailable — {m.get('reason', '')}")


def render_markdown(report: dict) -> str:
    cov = report["coverage"]
    lines = ["# Profit & loss report", ""]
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
        f"- Timing values: {cov['timing_values'] or 'none (no timing field)'}",
    ]
    if cov["parse_errors"]:
        lines.append(f"- Parse errors (values dropped): {cov['parse_errors']}")

    st = report["statement"]
    lines += ["", "## P&L statement", ""]
    if not st.get("available"):
        lines.append(f"Unavailable — {st.get('reason', '')}")
    else:
        sel = st["selection"]
        lines += [f"Period: {sel['period']}. Basis: {sel['basis_label']} "
                  f"({sel['rows_included']} rows included).", "",
                  "| Line | Amount | % of revenue |", "|---|---|---|"]
        s = st["statement"]
        for group, label in (("revenue", "Revenue"), ("cogs", "COGS")):
            lines.append(f"| **{label}** | {_fmt(s[group]['total'])} | "
                         f"{_fmt(s[group]['pct_of_revenue'])} |")
            for ln in s[group]["line_items"]:
                lines.append(f"| &nbsp;&nbsp;{ln['line_item']} | "
                             f"{_fmt(ln['total'])} | "
                             f"{_fmt(ln['pct_of_revenue'])} |")
        lines.append(f"| **Gross profit** | {_fmt(s['gross_profit'])} | "
                     f"{_margin(s['gross_margin_pct'])} |")
        lines.append(f"| **Operating expenses** | {_fmt(s['opex']['total'])} "
                     f"| {_fmt(s['opex']['pct_of_revenue'])} |")
        for ln in s["opex"]["line_items"]:
            lines.append(f"| &nbsp;&nbsp;{ln['line_item']} | "
                         f"{_fmt(ln['total'])} | "
                         f"{_fmt(ln['pct_of_revenue'])} |")
        lines.append(f"| **Operating profit** | "
                     f"{_fmt(s['operating_profit'])} | "
                     f"{_margin(s['operating_margin_pct'])} |")
        lines.append(f"| Other income | {_fmt(s['other_income']['total'])} "
                     f"| {_fmt(s['other_income']['pct_of_revenue'])} |")
        lines.append(f"| Other expense | "
                     f"{_fmt(s['other_expense']['total'])} | "
                     f"{_fmt(s['other_expense']['pct_of_revenue'])} |")
        lines.append(f"| **Net profit** | {_fmt(s['net_profit'])} | "
                     f"{_margin(s['net_margin_pct'])} |")
        if st["unclassified"]:
            lines += ["", "Unclassified (excluded from net profit): " +
                      ", ".join(f"{u['category']}={_fmt(u['total'])}"
                                for u in st["unclassified"])]
        for w in st["warnings"]:
            lines.append(f"- Warning: {w}")

    cmp_ = report["comparison"]
    lines += ["", "## Period comparison & variance drivers", ""]
    if not cmp_.get("available"):
        lines.append(f"Unavailable — {cmp_.get('reason', '')}")
    else:
        lines += [f"{cmp_['period_b']} vs {cmp_['period_a']} "
                  f"(basis: {cmp_['basis_view']}). Net profit "
                  f"{_fmt(cmp_['net_profit']['period_a'])} → "
                  f"{_fmt(cmp_['net_profit']['period_b'])} "
                  f"(delta {_fmt(cmp_['net_profit']['delta'])}).", "",
                  "| Driver (group / line) | Period A | Period B | Delta | "
                  "Contribution to net change |",
                  "|---|---|---|---|---|"]
        for d in cmp_["variance_drivers"]:
            lines.append(f"| {d['group']} / {d['line_item']} | "
                         f"{_fmt(d['period_a'])} | {_fmt(d['period_b'])} | "
                         f"{_fmt(d['delta'])} | "
                         f"{_fmt(d['contribution_to_net_change'])} |")
        rec = cmp_["reconciliation"]
        lines.append(f"\nDriver contributions sum to "
                     f"{_fmt(rec['sum_of_driver_contributions'])}, net "
                     f"change {_fmt(rec['net_profit_change'])} "
                     f"(matches: {rec['matches']}).")

    for key, title in (("breakdown_by_product", "Breakdown by product"),
                       ("breakdown_by_channel", "Breakdown by channel")):
        bd = report[key]
        lines += ["", f"## {title}", ""]
        if not bd.get("available"):
            lines.append(f"Unavailable — {bd.get('reason', '')}")
            continue
        lines += [f"_{bd['allocation_note']}_", "",
                  "| Segment | Revenue | Share % | COGS | Gross profit | "
                  "Gross margin % | Tagged opex | Profit after tagged opex |",
                  "|---|---|---|---|---|---|---|---|"]
        for s in bd["segments"]:
            lines.append(
                f"| {s['segment']} | {_fmt(s['revenue'])} | "
                f"{_fmt(s['revenue_share_pct'])} | {_fmt(s['cogs'])} | "
                f"{_fmt(s['gross_profit'])} | {_fmt(s['gross_margin_pct'])} "
                f"| {_fmt(s['tagged_opex'])} | "
                f"{_fmt(s['profit_after_tagged_opex'])} |")

    be = report["break_even_derived"]
    lines += ["", "## Break-even (derived inputs)", ""]
    if not be.get("available"):
        lines.append(f"Unavailable — {be.get('reason', '')}")
    else:
        lines += [
            f"- Price/unit {_fmt(be['price_per_unit'])}, variable "
            f"cost/unit {_fmt(be['variable_cost_per_unit'])}, contribution "
            f"{_fmt(be['contribution_per_unit'])} "
            f"({_fmt(be['contribution_margin_pct'])}%)",
            f"- Fixed costs {_fmt(be['fixed_costs'])}",
            f"- Break-even: **{_fmt(be['break_even_units'])} units** "
            f"({be['break_even_units_whole']} whole units), revenue "
            f"**{_fmt(be['break_even_revenue'])}**",
            f"- Input sources: {be['input_sources']}",
            f"- _{be['note']}_",
        ]
    lines.append("")
    return "\n".join(lines)
