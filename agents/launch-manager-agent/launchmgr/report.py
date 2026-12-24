"""Report assembly + Markdown rendering."""
from __future__ import annotations

from .core import go_no_go, risk_register, run_checklist, timeline


def build_report(store, as_of=None) -> dict:
    return {
        "data_label": store.get("label") or "user-supplied store (unlabeled)",
        "timeline": timeline(store, as_of=as_of),
        "checklist_run": run_checklist(store, as_of=as_of),
        "checklist": store["checklist"],
        "risks": risk_register(store),
        "comms": store["comms"],
        "gate": go_no_go(store, as_of=as_of),
        "gate_decisions": store["gate_decisions"],
        "launch_executed": False,
    }


def render_markdown(report: dict) -> str:
    t, run, gate = report["timeline"], report["checklist_run"], report["gate"]
    L = ["# Launch report", "", f"Data: {report['data_label']}", "",
         "## Timeline", "",
         f"- Launch: {t['launch_name']} on {t['launch_date']} "
         f"(days_to_launch={t['days_to_launch']}"
         + (f"; {t['reason']}" if t.get("reason") else "") + ")"]
    for m in t["milestones"]:
        L.append(f"- [{m['status']}] {m['id']} {m['title']} — {m['date']}")
    L += ["", "## Checklist run", "",
          f"- Items: {run['items']} by status {run['by_status']}; required "
          f"{run['required_complete']}/{run['required_items']} "
          f"({run['required_completion_pct']}%) passed={run['passed']}"]
    for f in run["failing_required"]:
        L.append(f"- Failing required: {f['id']} {f['title']} "
                 f"[{f['status']}] owner={f['owner']}")
    r = report["risks"]
    L += ["", "## Risk / blocker register", "",
          f"- Total {r['total']}, open {r['open']}, open by severity "
          f"{r['open_by_severity']}"]
    for item in r["items"]:
        L.append(f"- [{item['status']}] {item['id']} ({item['kind']}/"
                 f"{item['severity']}) {item['title']}")
    L += ["", "## Comms drafts (approval-gated, never dispatched here)", ""]
    for c in report["comms"]:
        L.append(f"- [{c['status']}] {c['id']} {c['title']} via "
                 f"{c['channel']} approved_by={c.get('approved_by')}")
    L += ["", "## Go / no-go gate", "",
          f"- Recommendation: **{gate['recommendation']}** "
          f"(launch_executed={gate['launch_executed']})"]
    for b in gate["hard_blockers"]:
        L.append(f"- Hard blocker: {b}")
    for c in gate["conditions"]:
        L.append(f"- Condition: {c}")
    L.append(f"- {gate['note']}")
    return "\n".join(L).rstrip() + "\n"
