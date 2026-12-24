"""analyze() assembly + Markdown rendering."""
from __future__ import annotations

from .portfolio import allocation, dividends, expense_drag

DISCLAIMER = ("Paper-only analysis of files you supplied. No broker access, "
              "no live prices, no orders placed, no profit promised. Tax "
              "figures are estimates, not tax advice.")


def analyze(ds, years=10, gross_return_pct=None, dividend_years=5,
            dividend_growth_pct=0.0):
    return {
        "disclaimer": DISCLAIMER,
        "synthetic_sample": ds.synthetic,
        "allocation": allocation(ds),
        "dividends": dividends(ds, years=dividend_years,
                               growth_pct=dividend_growth_pct),
        "expenses": expense_drag(ds, years=years,
                                 gross_return_pct=gross_return_pct),
    }


def _fmt(v):
    return "unavailable" if v is None else f"{v:,.2f}"


def render_markdown(rep):
    a = rep["allocation"]
    lines = ["# Stocks & ETF portfolio report (paper only)", "",
             f"> {rep['disclaimer']}", ""]
    if rep.get("synthetic_sample"):
        lines += ["> **SYNTHETIC SAMPLE DATA** - generated example, not "
                  "real holdings.", ""]
    cov = a["coverage"]
    lines += [f"Coverage: {cov['rows']} holdings from `{cov['source']}`; "
              f"mapped {cov['mapped_fields']}; "
              f"missing {cov['missing_fields']}.", "",
              f"**Total value (supplied prices): {_fmt(a['total_value'])}**",
              "", "| Ticker | Shares | Price | Value | Weight % | Sector |",
              "|---|---|---|---|---|---|"]
    for h in a["holdings"]:
        lines.append(f"| {h['ticker']} | {h['shares']} | {h['price']} | "
                     f"{_fmt(h['value'])} | {h['weight_pct']} | "
                     f"{h['sector'] or 'unavailable'} |")
    d = rep["dividends"]["portfolio"]
    lines += ["", "## Dividends (supplied data)"]
    if d.get("available"):
        lines.append(f"- Annual income: {_fmt(d['annual_income'])}; "
                     f"portfolio yield {d['portfolio_yield_pct']}%")
    else:
        lines.append(f"- Unavailable: {d['reason']}")
    e = rep["expenses"]
    lines += ["", "## Expense drag"]
    if e["portfolio"].get("available"):
        lines.append(f"- Weighted expense ratio "
                     f"{e['portfolio']['weighted_expense_ratio_pct']}%; "
                     f"annual drag "
                     f"{_fmt(e['portfolio']['annual_drag_dollars'])}")
        hz = e["horizon_drag"]
        if hz.get("available"):
            lines.append(f"- Horizon estimate ({hz['years']}y at assumed "
                         f"{hz['assumption_gross_return_pct_per_year']}% "
                         f"gross/yr, hypothetical): cumulative drag "
                         f"{_fmt(hz['cumulative_drag_dollars'])}")
        else:
            lines.append(f"- Horizon drag unavailable: {hz['reason']}")
    else:
        lines.append(f"- Unavailable: {e['portfolio']['reason']}")
    lines += ["", "Past performance does not predict future results."]
    return "\n".join(lines) + "\n"
