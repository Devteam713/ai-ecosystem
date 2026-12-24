"""Full analysis assembly + Markdown report (PII masked throughout)."""
from __future__ import annotations

from datetime import date

from .analytics import (campaign_tracker, content_calendar,
                        department_risk_trend, policy_tracking,
                        training_tracking)
from .ingest import coverage

BOUNDARY = ("Tracker only for an authorized internal security-awareness "
            "program: results analytics over operator-supplied counts. "
            "No sending, no lure creation, no targeting of third parties.")


def resolve_as_of(ds, as_of=None):
    return as_of or ds.get("as_of_in_file") or date.today()


def analyze(ds, as_of=None, repeat_threshold=2):
    as_of = resolve_as_of(ds, as_of)
    return {
        "boundary": BOUNDARY,
        "coverage": coverage(ds),
        "as_of": as_of.isoformat(),
        "campaigns": campaign_tracker(ds, repeat_threshold),
        "training": training_tracking(ds, as_of),
        "policies": policy_tracking(ds, as_of),
        "calendar": content_calendar(ds, as_of),
        "department_risk": department_risk_trend(ds, as_of),
    }


def _fmt_rate(r):
    if not isinstance(r, dict) or not r.get("available"):
        reason = r.get("reason", "") if isinstance(r, dict) else ""
        return f"unavailable — {reason}"
    return f"{r['value']:.2f}%"


def _section_unavailable(lines, title, section):
    lines += [f"## {title}", "", f"Unavailable — {section.get('reason', '')}",
              ""]


def render_markdown(report):
    cov = report["coverage"]
    lines = ["# Security awareness report", "",
             f"> {report['boundary']}", ""]
    if cov.get("synthetic_sample"):
        lines += ["> **SYNTHETIC SAMPLE DATA** — generated example data, "
                  "not a real organization's records. Numbers below "
                  "describe the sample only.", ""]
    lines += [f"- Source: `{cov['source']}`",
              f"- As of: {report['as_of']}",
              f"- Sections present: "
              f"{', '.join(cov['sections_present']) or 'none'}",
              f"- Sections missing: "
              f"{', '.join(cov['sections_missing']) or 'none'}",
              f"- Counts: {cov['counts']}", ""]

    camp = report["campaigns"]
    if not camp.get("available"):
        _section_unavailable(lines, "Campaign tracker", camp)
    else:
        lines += ["## Campaign tracker (supplied results only)", "",
                  "| Campaign | Date | Sent | Opened | Clicked | Reported "
                  "| Click % | Report % | Resilience % |",
                  "|---|---|---|---|---|---|---|---|---|"]
        for c in camp["campaigns"]:
            r = c["rates"]
            lines.append(
                f"| {c['campaign_id']} | {c['date'] or 'unavailable'} | "
                f"{c['sent']} | {c['opened']} | {c['clicked']} | "
                f"{c['reported']} | {_fmt_rate(r['click_rate_pct'])} | "
                f"{_fmt_rate(r['report_rate_pct'])} | "
                f"{_fmt_rate(r['resilience_pct'])} |")
            for w in c["warnings"]:
                lines.append(f"- Warning ({c['campaign_id']}): {w}")
        o = camp["overall_rates"]
        lines += ["",
                  f"Overall click rate: {_fmt_rate(o['click_rate_pct'])}; "
                  f"report rate: {_fmt_rate(o['report_rate_pct'])}; "
                  f"open rate: {_fmt_rate(o['open_rate_pct'])}.", ""]
        rep = camp["repeat_clickers"]
        lines += ["### Repeat clickers (masked)", ""]
        if not rep.get("available"):
            lines += [f"Unavailable — {rep.get('reason', '')}", ""]
        else:
            lines.append(
                f"Threshold: clicked in >= {rep['threshold_click_campaigns']} "
                f"campaigns. Flagged: {rep['flagged_count']} of "
                f"{rep['people_with_click_results']} people with click "
                "results. Flags prompt refresher training, not discipline.")
            lines.append("")
            for f in rep["flagged"]:
                lines.append(
                    f"- {f['person_masked']} — clicked in "
                    f"{f['click_campaigns']} campaigns "
                    f"({', '.join(f['campaign_ids'])}), departments: "
                    f"{', '.join(f['departments'])}")
            lines.append("")

    for title, key in (("Training completion", "training"),
                       ("Policy acknowledgment", "policies")):
        sec = report[key]
        if not sec.get("available"):
            _section_unavailable(lines, title, sec)
            continue
        lines += [f"## {title}", "",
                  f"- Completion: {_fmt_rate(sec['completion_rate_pct'])} "
                  f"({sec['completed']} of "
                  f"{sec['completed'] + sec['not_completed']} known-status; "
                  f"{sec['unknown_status']} unknown)",
                  f"- Overdue: {sec['overdue_count']}", "",
                  "| Department | Records | Completed | Rate |",
                  "|---|---|---|---|"]
        for g in sec["by_department"]:
            lines.append(f"| {g['group']} | {g['records']} | "
                         f"{g['completed']} | "
                         f"{_fmt_rate(g['completion_rate_pct'])} |")
        lines.append("")
        for o in sec["overdue"][:20]:
            lines.append(f"- Overdue: {o['person_masked']} "
                         f"({o['department']}) — {o['item']}, due "
                         f"{o['due_date']} ({o['days_overdue']}d)")
        if sec["overdue"]:
            lines.append("")

    cal = report["calendar"]
    if not cal.get("available"):
        _section_unavailable(lines, "Awareness content calendar", cal)
    else:
        nxt = cal["next_upcoming"]
        lines += ["## Awareness content calendar", "",
                  f"- Items: {cal['items_total']}; upcoming: "
                  f"{cal['upcoming_count']}; overdue planned: "
                  f"{len(cal['overdue_planned'])}",
                  f"- Next upcoming: "
                  + (f"{nxt['date']} — {nxt['topic']} ({nxt['channel']})"
                     if nxt else "unavailable (none scheduled)"),
                  f"- Months covered: "
                  f"{', '.join(cal['months_covered']) or 'unavailable'}",
                  f"- Gap months: {', '.join(cal['gap_months']) or 'none'}",
                  ""]

    risk = report["department_risk"]
    if not risk.get("available"):
        _section_unavailable(lines, "Department risk trend", risk)
    else:
        lines += ["## Department risk trend", "",
                  f"_{risk['definition']}_", "",
                  "| Department | Latest | Click % | Report % | "
                  "Risk index (pp) | Trend | Flags |",
                  "|---|---|---|---|---|---|---|"]
        for d in risk["departments"]:
            latest = d["points"][-1]
            trend = (f"{d['trend']['direction']} "
                     f"({d['trend']['risk_index_delta_pp']:+.2f}pp)"
                     if d["trend"].get("available")
                     else "unavailable")
            lines.append(
                f"| {d['department']} | {d['latest_period'] or 'unavailable'}"
                f" | {_fmt_rate(latest['click_rate_pct'])} | "
                f"{_fmt_rate(latest['report_rate_pct'])} | "
                f"{latest['risk_index_pp']} | {trend} | "
                f"{'; '.join(d['flags']) or 'none'} |")
        lines.append("")
    lines.append("_Person identifiers are masked in this report. Missing "
                 "data is unavailable, never invented._")
    lines.append("")
    return "\n".join(lines)
