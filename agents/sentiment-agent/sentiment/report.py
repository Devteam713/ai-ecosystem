"""Markdown rendering."""
from __future__ import annotations

def render_markdown(r):
    c, a = r["coverage"], r["aggregate_index"]
    lines = ["# Sentiment report (lexicon heuristic)", "",
             f"- Data: {c['data_label']}",
             f"- Documents: {c['documents_scored']}  Range: {c['date_range']}  "
             f"Sources: {', '.join(c['sources'])}",
             f"- Aggregate index (mean score): {a['index_mean_score']}  "
             f"positive {a['positive_share']:.0%} / negative {a['negative_share']:.0%} / "
             f"neutral {a['neutral_share']:.0%}", ""]
    if isinstance(r["index_over_time"], list):
        lines.append("## Index over time")
        for row in r["index_over_time"]:
            lines.append(f"- {row['date']}: {row['index_mean_score']} "
                         f"({row['documents']} docs)")
        lines.append("")
    lines.append("## Source breakdown")
    for src, v in r["source_breakdown"].items():
        lines.append(f"- {src}: {v['index_mean_score']} ({v['documents']} docs)")
    if r["caveats"]:
        lines += ["", "## Caveats"] + [f"- {x}" for x in r["caveats"]]
    lines += ["", f"_{r['disclaimer']}_"]
    return "\n".join(lines) + "\n"
