"""Markdown rendering of analyze()."""
from __future__ import annotations
import json

def render_markdown(r):
    c = r["coverage"]
    lines = ["# Market structure report", "",
             f"- Data: {c['data_label']}",
             f"- Bars: {c['bars']}  Range: {c['date_range']}  "
             f"Invalid bars: {c['invalid_ohlc_bars']}",
             f"- Missing fields: {c['missing_fields'] or 'none'}", ""]
    reg = r["regime"]
    lines += ["## Regime",
              (f"- **{reg['regime']}** (ER {reg['efficiency_ratio_window']}, "
               f"window change {reg['window_change_pct']}%)"
               if reg.get("available") else f"- unavailable: {reg['reason']}"), ""]
    atr = r["atr_vol_context"]
    lines += ["## ATR / vol context",
              (f"- ATR({atr['period']}) {atr['atr']} "
               f"({atr['atr_pct_of_last_close']}% of last close), "
               f"percentile {atr['atr_pct_percentile_vs_own_history']} "
               f"-> {atr['vol_context']}"
               if atr.get("available") else f"- unavailable: {atr['reason']}"), ""]
    lv = r["derived_levels"]
    lines += ["## Derived levels (descriptive, method in JSON output)"]
    if lv.get("available"):
        for z in lv["resistance_candidates_from_swing_highs"]:
            lines.append(f"- resistance candidate {z['price']} "
                         f"({z['touches']} touches, {z['distance_pct_from_last_close']}% vs last close)")
        for z in lv["support_candidates_from_swing_lows"]:
            lines.append(f"- support candidate {z['price']} "
                         f"({z['touches']} touches, {z['distance_pct_from_last_close']}% vs last close)")
    else:
        lines.append(f"- unavailable: {lv['reason']}")
    br = r["structure_breaks"]
    lines += ["", "## Structure breaks",
              f"- Swing sequence: {br.get('swing_sequence')}",
              f"- Flags: {json.dumps(br.get('break_flags', []))}",
              "", f"_{r['disclaimer']}_"]
    return "\n".join(lines) + "\n"
