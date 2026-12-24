"""Markdown rendering."""
from __future__ import annotations

def _line(name, st):
    if not st.get("trades"):
        return f"- {name}: no trades"
    return (f"- {name}: {st['trades']} trades, net {st['net_pnl']}, "
            f"win rate {st['win_rate']:.0%}, expectancy/trade "
            f"{st['expectancy_per_trade']}"
            + (" (small sample)" if st["small_sample"] else ""))

def render_markdown(r):
    c, o = r["coverage"], r["overall"]
    lines = ["# Trade journal report", "",
             f"- Data: {c['data_label']}",
             f"- Trades: {c['trades_imported']}  Range: {c['date_range']}  "
             f"Skipped (no P&L): {c['skipped_no_pnl']}",
             f"- Net P&L {o['net_pnl']}, win rate {o['win_rate']:.0%}, "
             f"expectancy/trade {o['expectancy_per_trade']}, "
             f"profit factor {o['profit_factor']}",
             f"- Max drawdown on cumulative P&L: "
             f"{r['max_drawdown_usd_on_cumulative_pnl']}", ""]
    adh = r["rule_adherence"]
    lines.append("## Rule adherence")
    if adh.get("available"):
        lines.append(f"- Mean adherence {adh['mean_adherence']:.0%} over "
                     f"{adh['trades_scored']} scored trades; fully adherent "
                     f"{adh['fully_adherent_share']:.0%}")
        lines.append(_line("fully adherent", adh["fully_adherent_stats"]))
        lines.append(_line("rule-breaking", adh["rule_breaking_stats"]))
    else:
        lines.append(f"- unavailable: {adh['reason']}")
    for title, key in [("By setup", "performance_by_setup"),
                       ("By mistake tag", "performance_by_mistake_tag"),
                       ("By weekday", "performance_by_weekday"),
                       ("By month", "performance_by_month")]:
        lines += ["", f"## Performance {title.lower()}"]
        if r[key]:
            lines += [_line(k, v) for k, v in r[key].items()]
        else:
            lines.append("- unavailable: field not supplied in journal")
    lines += ["", f"_{r['disclaimer']}_"]
    return "\n".join(lines) + "\n"
