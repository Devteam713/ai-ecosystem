"""Markdown rendering."""
from __future__ import annotations

def render_markdown(r):
    c, ks = r["coverage"], r["kill_switch"]
    lines = ["# Trading risk report (paper)", "",
             f"- Data: {c['data_label']}",
             f"- Equity supplied: {c['equity_supplied']}  Positions: {c['positions']}",
             f"- Kill-switch (paper, executes nothing): "
             f"{'HALT SIMULATED ENTRIES' if ks['halt_simulated_entries'] else 'no breach'}", ""]
    heat = r["portfolio_heat"]
    lines.append("## Portfolio heat")
    if heat.get("available"):
        lines.append(f"- Heat {heat['portfolio_heat_pct']}% "
                     f"(${heat['total_open_risk_usd']} open risk)"
                     + (" — LOWER BOUND, stopless positions present"
                        if heat["heat_is_lower_bound"] else ""))
        for p in heat["positions"]:
            lines.append(f"- {p['symbol']}: risk {p['risk_usd']} "
                         f"({p['risk_pct_of_equity']}% of equity)")
    else:
        lines.append(f"- unavailable: {heat['reason']}")
    corr = r["correlation"]
    lines += ["", "## Correlation (supplied returns)"]
    lines.append(f"- avg pairwise {corr['average_pairwise_correlation']}, "
                 f"max pair {corr['max_pair_correlation']}"
                 if corr.get("available") else f"- unavailable: {corr['reason']}")
    dd = r["drawdown"]
    lines += ["", "## Drawdown"]
    lines.append(f"- max {dd['max_drawdown_pct']}%, current {dd['current_drawdown_pct']}%"
                 if dd.get("available") else f"- unavailable: {dd['reason']}")
    lines += ["", "## Kill-switch checks"]
    for chk in ks["checks"]:
        lines.append(f"- [{chk['status']}] {chk['rule']}: {chk['detail']}")
    lines += ["", f"_{r['disclaimer']}_"]
    return "\n".join(lines) + "\n"
