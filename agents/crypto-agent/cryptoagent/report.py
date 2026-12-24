"""Markdown report over a portfolio result."""
from __future__ import annotations


def _fmt(v):
    if isinstance(v, dict) and v.get("available") is False:
        return f"unavailable ({v['reason']})"
    return f"{v:,.2f}" if isinstance(v, (int, float)) else str(v)


def render_markdown(result: dict) -> str:
    cov = result["coverage"]
    lines = ["# Crypto portfolio report (PAPER ONLY)", ""]
    if cov["synthetic_sample"]:
        lines += ["> **SYNTHETIC SAMPLE DATA** - generated example, not "
                  "real holdings or market prices.", ""]
    lines += [
        f"- Source: `{cov['source']}` ({result['input_kind']}, "
        f"{cov['rows']} rows)",
        f"- Date range: {cov['date_range'] or 'unavailable'}",
        "- Prices: user-supplied only; no live feed, no wallet/exchange "
        "access, nothing executed.",
        "",
        "| Asset | Qty | Supplied price | Value | Alloc % | FIFO basis | "
        "Avg basis | Realized (FIFO) | Unrealized (FIFO) |",
        "|---|---|---|---|---|---|---|---|---|",
    ]
    for asset, e in result["assets"].items():
        lines.append(
            f"| {asset} | {e['quantity']:g} | "
            f"{_fmt(e['supplied_price'])} | {_fmt(e['market_value'])} | "
            f"{_fmt(e['allocation_pct'])} | "
            f"{_fmt(e['fifo']['cost_basis_remaining'])} | "
            f"{_fmt(e['average']['cost_basis_remaining'])} | "
            f"{_fmt(e['fifo']['realized_pnl'])} | "
            f"{_fmt(e['fifo']['unrealized_pnl'])} |")
    t = result["totals"]
    lines += ["", "## Totals", "",
              f"- Market value: {_fmt(t['market_value'])}",
              f"- Realized P&L (FIFO): {_fmt(t['realized_pnl_fifo'])}",
              f"- Realized P&L (average): "
              f"{_fmt(t['realized_pnl_average'])}",
              f"- Unrealized P&L (FIFO): "
              f"{_fmt(t['unrealized_pnl_fifo'])}",
              f"- Unrealized P&L (average): "
              f"{_fmt(t['unrealized_pnl_average'])}",
              "", "## Notes", ""]
    lines += [f"- {n}" for n in result["notes"]]
    lines += ["- Past performance and backtests do not guarantee future "
              "results; this is not financial or tax advice."]
    return "\n".join(lines) + "\n"
