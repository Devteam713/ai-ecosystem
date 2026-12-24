"""Training reports: before/after metrics per agent.

Split is the midpoint of the experience history by default, or an explicit
`split_at` ISO timestamp. "After" lessons/params counts come from lesson
created_at and the adaptation audit trail. This reports recorded numbers;
it does not prove adaptation caused any change (no control group).
"""
from __future__ import annotations

from .adaptation import read_audit, read_params
from .drift import detect_drift
from .experience import read_experiences, summarize
from .lessons import read_lessons
from .store import parse_iso


def training_report(home, agent: str, split_at: str | None = None) -> dict:
    experiences = read_experiences(home, agent)
    if split_at:
        cutoff = parse_iso(split_at)
        before = [e for e in experiences if parse_iso(e["timestamp"]) < cutoff]
        after = [e for e in experiences if parse_iso(e["timestamp"]) >= cutoff]
        split_desc = f"split_at {split_at}"
    else:
        mid = len(experiences) // 2
        before, after = experiences[:mid], experiences[mid:]
        split_desc = f"midpoint split ({mid} before / {len(after)} after)"
    lessons = read_lessons(home, agent)
    audit = read_audit(home, agent)
    if split_at:
        lessons_after = [l for l in lessons
                         if parse_iso(l["created_at"]) >= cutoff]
        audit_after = [a for a in audit
                       if parse_iso(a["timestamp"]) >= cutoff]
    else:
        lessons_after, audit_after = lessons, audit
    b, a = summarize(before), summarize(after)
    def delta(key):
        return None if b[key] is None or a[key] is None \
            else round(a[key] - b[key], 4)
    return {
        "agent": agent, "split": split_desc,
        "before": b, "after": a,
        "delta": {"success_rate": delta("success_rate"),
                  "mean_feedback": delta("mean_feedback")},
        "lessons_total": len(lessons), "lessons_added": len(lessons_after),
        "params_changed": sum(1 for x in audit_after if x.get("changed")),
        "adaptation_evaluations": len(audit_after),
        "distinct_params_changed": sorted(
            {x["name"] for x in audit_after if x.get("changed")}),
        "current_params": read_params(home, agent),
        "drift": detect_drift(home, agent),
        "caveat": "before/after on recorded feedback only; no control "
                  "group, so this does not prove adaptation caused a change",
    }


def render_markdown(report: dict) -> str:
    b, a, d = report["before"], report["after"], report["delta"]
    def fmt(v):
        return "unavailable (no data)" if v is None else str(v)
    lines = [
        f"# Training report: {report['agent']}",
        "",
        f"Split: {report['split']}. Feedback-driven adaptation only — "
        "not ML/neural training.",
        "",
        "| metric | before | after | delta |",
        "|---|---|---|---|",
        f"| experiences | {b['count']} | {a['count']} | — |",
        f"| success rate | {fmt(b['success_rate'])} | "
        f"{fmt(a['success_rate'])} | {fmt(d['success_rate'])} |",
        f"| mean feedback | {fmt(b['mean_feedback'])} | "
        f"{fmt(a['mean_feedback'])} | {fmt(d['mean_feedback'])} |",
        "",
        f"- Lessons: {report['lessons_total']} total, "
        f"{report['lessons_added']} added in period",
        f"- Params changed: {report['params_changed']} change(s) across "
        f"{report['distinct_params_changed'] or 'none'} "
        f"({report['adaptation_evaluations']} evaluations audited)",
        f"- Drift: {report['drift']['status']} — {report['drift']['reason']}",
        f"- Caveat: {report['caveat']}",
    ]
    return "\n".join(lines) + "\n"
