"""Report assembly + Markdown rendering."""
from __future__ import annotations

from .core import (backlog_summary, experiment_view, metrics_tree,
                   rank_roadmap, release_notes, roadmap_summary, story_text)


def build_report(store) -> dict:
    return {
        "data_label": store.get("label") or "user-supplied store (unlabeled)",
        "roadmap": roadmap_summary(store),
        "rice_ranking": rank_roadmap(store),
        "backlog": backlog_summary(store),
        "stories": [{**s, "story": story_text(s)} for s in store["stories"]],
        "metrics": metrics_tree(store),
        "experiments": [experiment_view(e) for e in store["experiments"]],
        "release_notes": release_notes(store),
    }


def render_markdown(report: dict) -> str:
    L = ["# Product report", "", f"Data: {report['data_label']}", "",
         "## Roadmap", "",
         f"- Items: {report['roadmap']['items']}  "
         f"by status: {report['roadmap']['by_status']}",
         f"- By quarter: {report['roadmap']['by_quarter']}", "",
         "## RICE ranking", "",
         "| Rank | Item | RICE | Reach | Impact | Confidence | Effort |",
         "|---|---|---|---|---|---|---|"]
    for s in report["rice_ranking"]["ranked"]:
        L.append(f"| {s['rank']} | {s['title']} ({s['id']}) | {s['value']} | "
                 f"{s['reach']} | {s['impact']} | {s['confidence']} | {s['effort']} |")
    for s in report["rice_ranking"]["unscored"]:
        L.append(f"- Unscored: {s['title']} ({s['id']}) — {s['reason']}")
    b = report["backlog"]
    L += ["", "## Backlog", "",
          f"- Stories: {b['stories']} by status {b['by_status']}; "
          f"points {b['points_by_status']}; unestimated {b['unestimated_stories']}"]
    for s in report["stories"]:
        ac = "; ".join(s["acceptance_criteria"]) or "unavailable (none recorded)"
        L.append(f"- [{s['status']}] {s['id']} ({s['points']} pts): {s['story']} "
                 f"Acceptance: {ac}")
    m = report["metrics"]
    L += ["", "## Metrics tree", ""]
    ns = m["north_star"]
    L.append(f"- North star: {ns.get('name', 'unavailable')} "
             f"current={ns.get('current')} target={ns.get('target')} "
             f"progress_pct={ns.get('progress_pct')}"
             + (f" ({ns['reason']})" if ns.get("reason") else ""))
    for im in m["input_metrics"]:
        L.append(f"  - {im['name']}: current={im.get('current')} "
                 f"target={im.get('target')} progress_pct={im.get('progress_pct')}"
                 + (f" ({im['reason']})" if im.get("reason") else ""))
    L += ["", "## Experiments", ""]
    if not report["experiments"]:
        L.append("- None recorded.")
    for e in report["experiments"]:
        L.append(f"- {e['id']} {e['name']}: hypothesis \"{e['hypothesis']}\" "
                 f"metric={e['metric']} baseline={e.get('baseline')} "
                 f"result={e.get('result')} lift_pct={e.get('lift_pct')} "
                 f"decision={e['decision']}"
                 + (f" ({e['reason']})" if e.get("reason") else ""))
    L += ["", report["release_notes"]["markdown"]]
    return "\n".join(L).rstrip() + "\n"
