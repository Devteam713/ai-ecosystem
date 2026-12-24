"""Summary + Markdown report. Empty sections stay labeled empty."""
from __future__ import annotations
from .core import applications_register, prep_register, resumes_register, skills_register
from .ingest import coverage

def summarize(data, as_of, window_days=30):
    return {"coverage": coverage(data, as_of),
            "applications": applications_register(data, as_of, min(window_days, 14)),
            "resume_versions": resumes_register(data, as_of),
            "interview_prep": prep_register(data, as_of, min(window_days, 14)),
            "skills": skills_register(data, as_of, window_days),
            "approval_gates": {"applications_submitted": False,
                               "note": "tracking only; submitting an application or sending a resume needs Erik's explicit approval"}}

def render_markdown(s):
    c = s["coverage"]; lines = ["# Career Agent report", "",
        f"As of {c['as_of']} · user-entered only · applications {c['applications']} · resumes {c['resume_versions']} · prep {c['interview_prep']} · skills {c['skills']}"]
    if c.get("data_label"): lines.append(f"Data label: {c['data_label']}")
    a = s["applications"]; lines += ["", "## Applications"]
    if a["empty_state"]: lines.append(a["empty_state"])
    for x in a["applications"]:
        lines.append(f"- {x['company']} — {x['role']} [{x['status']}] applied {x['applied_date'] or '?'} next {x['next_step_date'] or 'unavailable'} ({x['next_step_status']})")
    r = s["resume_versions"]; lines += ["", "## Resume versions"]
    if r["empty_state"]: lines.append(r["empty_state"])
    for x in r["resume_versions"]:
        lines.append(f"- {x['version']} ({x['date'] or '?'}) target {x['target_role'] or '-'}")
    p = s["interview_prep"]; lines += ["", "## Interview prep"]
    if p["empty_state"]: lines.append(p["empty_state"])
    for x in p["interview_prep"]:
        lines.append(f"- {x['date'] or '?'} {x['company'] or '-'} {x['role'] or ''} topics {', '.join(x['topics']) or '-'} completed {x['completed']}")
    k = s["skills"]; lines += ["", "## Skills / certifications"]
    if k["empty_state"]: lines.append(k["empty_state"])
    for x in k["skills"]:
        lines.append(f"- {x['name']} [{x['status']}] expires {x['expires'] or 'not supplied'}")
    lines += ["", "Tracking only: no applications submitted, no history invented."]
    return "\n".join(lines) + "\n"
