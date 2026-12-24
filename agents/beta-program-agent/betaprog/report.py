"""Report assembly + Markdown rendering. Tester PII stays masked."""
from __future__ import annotations

from .core import exit_readiness, roster_summary, triage


def build_report(store) -> dict:
    return {
        "data_label": store.get("label") or "user-supplied store (unlabeled)",
        "roster": roster_summary(store),
        "triage": triage(store),
        "exit": exit_readiness(store),
        "invites_sent_by_agent": False,
        "beta_exit_executed": False,
    }


def render_markdown(report: dict) -> str:
    r, t, e = report["roster"], report["triage"], report["exit"]
    L = ["# Beta program report", "", f"Data: {report['data_label']}", "",
         "## Tester roster (PII masked)", "",
         f"- Testers: {r['testers']} by status {r['by_status']}"]
    for tv in r["roster_masked"]:
        L.append(f"- {tv['id']} {tv['name_masked']} <{tv['email_masked']}> "
                 f"[{tv['status']}] wave={tv['wave_id']}")
    L += ["", "## Cohort / invite waves", ""]
    for w in r["waves"]:
        L.append(f"- {w['id']} {w['name']} [{w['status']}] assigned="
                 f"{w['assigned']} capacity={w['capacity']} "
                 f"fill_pct={w['fill_pct']}")
    L += ["", "## Feedback triage", "",
          f"- Feedback: {t['feedback']} by category {t['by_category']}",
          f"- By status {t['by_status']}",
          f"- Sentiment (supplied tags only): {t['by_sentiment_supplied']}",
          f"- Bugs: {t['bugs']} by severity band "
          f"{t['bugs_by_severity_band']}, unscored {t['bugs_unscored']}, "
          f"mean severity {t['mean_bug_severity']}",
          f"- Open critical/high bugs: {t['open_critical_high_bugs']}"]
    for fb in t["items"]:
        sev = fb["severity"]
        L.append(f"- [{fb['status']}] {fb['id']} ({fb['category']}/"
                 f"{fb['sentiment_tag']}) {fb['title']} "
                 f"severity={sev['value']} band={sev['band']}")
    L += ["", "## Beta exit criteria", "",
          f"- Met {e['met']}/{e['total']}; unmet {e['unmet']}; "
          f"unavailable {e['unavailable']}; "
          f"ready_for_human_decision={e['ready_for_human_decision']} "
          f"(beta_exit_executed={e['beta_exit_executed']})"]
    for c in e["criteria"]:
        L.append(f"- [{c['status']}] {c['id']} {c['name']}: "
                 f"current={c.get('current')} {c['comparator']} "
                 f"target={c['target']} {c.get('unit') or ''}")
    return "\n".join(L).rstrip() + "\n"
