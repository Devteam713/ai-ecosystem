"""analyze() assembly + Markdown rendering (PII masked throughout)."""
from __future__ import annotations

from datetime import date

from .analytics import analytics
from .directory import directory
from .onboarding import onboarding
from .policies import policies
from .pto import pto
from .reviews import reviews
from .training import training


def analyze(data, as_of: date, expiring_within_days: int = 60):
    return {
        "coverage": data.coverage(),
        "as_of": as_of.isoformat(),
        "directory_summary": {k: v for k, v in directory(data).items()
                              if k != "employees"}
        if data.rows("employees") is not None else directory(data),
        "onboarding": onboarding(data, as_of),
        "pto": pto(data, as_of),
        "reviews": reviews(data, as_of),
        "training": training(data, as_of, expiring_within_days),
        "analytics": analytics(data, as_of),
        "policies": policies(data),
        "limits": "Planning/admin math over supplied records only. Not "
                  "legal, HR-policy, payroll or benefits advice; no "
                  "compliance determination is made.",
    }


def _section(lines, title, body):
    lines += ["", f"## {title}", ""]
    if isinstance(body, dict) and body.get("available") is False:
        lines.append(f"_Unavailable: {body.get('reason')}_")
        return False
    return True


def render_markdown(report):
    cov = report["coverage"]
    label = " — SYNTHETIC SAMPLE DATA" if cov["synthetic_sample"] else ""
    lines = [f"# Human Resources report{label}", "",
             f"As of {report['as_of']}. Sections present: "
             f"{cov['sections_present']}; missing: "
             f"{cov['sections_missing'] or 'none'}. "
             "Emails/phones masked.", "", f"_{report['limits']}_"]
    a = report["analytics"]
    if _section(lines, "Headcount & turnover", a):
        t = a["turnover_trailing_12m"]
        lines += [f"- Active headcount: **{a['headcount_active']}** "
                  f"by department {a['headcount_by_department']}",
                  f"- Hires (12m): {a['hires_trailing_12m']}; "
                  f"terminations (12m): {a['terminations_trailing_12m']}",
                  f"- Turnover (12m): "
                  + (f"**{t['value_pct']}%** ({t['method']})"
                     if t.get("available") else f"unavailable — {t['reason']}"),
                  f"- Avg tenure (active): {a['avg_tenure_years_active']} years"]
    o = report["onboarding"]
    if _section(lines, "Onboarding", o):
        lines += [f"- {o['employees_in_onboarding']} employees, "
                  f"{o['tasks_completed']}/{o['tasks_total']} tasks "
                  f"({o['overall_completion_pct']}%), "
                  f"{o['overdue_count']} overdue"]
        lines += [f"  - OVERDUE {x['name']} ({x['employee_id']}): "
                  f"{x['task']} due {x['due_date']} "
                  f"({x['days_overdue']}d)" for x in o["overdue"]]
    p = report["pto"]
    if _section(lines, "PTO", p):
        b = p["balances"]
        lines.append("- Balances: " + (
            f"avg {b['avg_balance_days']}d over "
            f"{b['employees_with_balance']} employees, "
            f"{len(b['low_balance'])} under 2d"
            if b["available"] else f"unavailable — {b['reason']}"))
        r = p["requests"]
        if r.get("available"):
            lines += [f"- Requests: {r['total']} {r['by_status']}; "
                      f"{len(r['pending'])} pending, "
                      f"{len(r['conflicts'])} overlap conflicts, "
                      f"{len(r['exceeds_known_balance'])} exceed known balance"]
        else:
            lines.append(f"- Requests unavailable: {r['reason']}")
    rv = report["reviews"]
    if _section(lines, "Performance reviews", rv):
        for cycle, c in rv["cycles"].items():
            lines.append(f"- {cycle}: {c['completed']}/{c['total']} "
                         f"({c['completion_pct']}%), {c['overdue_count']} "
                         f"overdue, ratings {c['ratings_distribution']}, "
                         f"avg {c['avg_numeric_rating']}")
    tr = report["training"]
    if _section(lines, "Training / certifications", tr):
        lines += [f"- {tr['records']} records: {tr['expired_count']} "
                  f"expired, {tr['expiring_soon_count']} expiring within "
                  f"{tr['expiring_within_days']}d, "
                  f"{tr['no_expiry_date_recorded']} with no expiry date"]
        lines += [f"  - EXPIRED {x['name']}: {x['course']} "
                  f"({x['expiry_date']})" for x in tr["expired"]]
        lines += [f"  - EXPIRING {x['name']}: {x['course']} "
                  f"({x['expiry_date']}, {x['days_until_expiry']}d)"
                  for x in tr["expiring_soon"]]
    pol = report["policies"]
    if _section(lines, "Policy acknowledgments", pol):
        for x in pol["policies"]:
            lines.append(f"- {x['name']} v{x['version']}: "
                         f"{x['acknowledged']}/{x['active_employees']} "
                         f"({x['acknowledgment_pct']}%), "
                         f"{x['missing_count']} missing")
    return "\n".join(lines) + "\n"
