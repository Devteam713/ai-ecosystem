"""Job applications, resume versions, interview prep, skills/certs.
User-entered data ONLY: this agent never invents employment history,
employers, dates, skills or certifications. Empty = labeled empty."""
from __future__ import annotations
from .ingest import due_status, parse_date, unavailable

__all__ = ["applications_register", "resumes_register", "prep_register", "skills_register"]
EMPTY = "no user-entered {what} - empty, not invented; Erik supplies real entries"

def applications_register(data, as_of, window_days=14):
    rows = []
    for a in data.get("applications") or []:
        applied = parse_date(a.get("applied_date"), "applied_date")
        nxt = parse_date(a.get("next_step_date"), "next_step_date")
        days = (nxt - as_of).days if nxt else None
        rows.append({"company": a["company"], "role": a["role"],
                     "status": a.get("status") or "saved",
                     "applied_date": applied.isoformat() if applied else None,
                     "next_step": a.get("next_step"),
                     "next_step_date": nxt.isoformat() if nxt else None,
                     "next_step_days_until": days,
                     "next_step_status": due_status(days, window_days) if nxt else "unavailable",
                     "source": a.get("source")})
    rows.sort(key=lambda r: (r["next_step_date"] is None, r["next_step_date"] or ""))
    counts = {}
    for r in rows: counts[r["status"]] = counts.get(r["status"], 0) + 1
    active = sum(1 for r in rows if r["status"] in ("applied", "screen", "interview", "offer"))
    return {"window_days": window_days, "status_counts": counts, "active": active,
            "next_step_overdue": sum(1 for r in rows if r["next_step_status"] == "overdue"),
            "note": "current-status snapshot of user-entered applications only; not a funnel history",
            "applications": rows,
            "empty_state": None if rows else EMPTY.format(what="job applications")}

def resumes_register(data, as_of):
    rows = [{"version": r["version"], "date": r.get("date"),
             "target_role": r.get("target_role"), "notes": r.get("notes"),
             "file": r.get("file")} for r in data.get("resume_versions") or []]
    rows.sort(key=lambda r: r["date"] or "", reverse=True)
    return {"count": len(rows), "latest": rows[0] if rows else None, "resume_versions": rows,
            "note": "register only; resume content/history is whatever Erik entered - never generated here",
            "empty_state": None if rows else EMPTY.format(what="resume versions")}

def prep_register(data, as_of, window_days=14):
    rows = []
    for p in data.get("interview_prep") or []:
        d = parse_date(p.get("date"), "prep date")
        days = (d - as_of).days if d else None
        rows.append({"company": p.get("company"), "role": p.get("role"),
                     "date": d.isoformat() if d else None, "days_until": days,
                     "topics": p.get("topics") or [], "notes": p.get("notes"),
                     "completed": bool(p.get("completed"))})
    rows.sort(key=lambda r: (r["date"] is None, r["date"] or ""))
    upcoming = [r for r in rows if r["days_until"] is not None and 0 <= r["days_until"] <= window_days and not r["completed"]]
    return {"window_days": window_days, "count": len(rows),
            "completed": sum(1 for r in rows if r["completed"]),
            "upcoming_incomplete": len(upcoming), "interview_prep": rows,
            "empty_state": None if rows else EMPTY.format(what="interview prep entries")}

def skills_register(data, as_of, window_days=30):
    rows = []
    for s in data.get("skills") or []:
        exp = parse_date(s.get("expires"), "expires")
        days = (exp - as_of).days if exp else None
        if exp is None: status = "no_expiry_supplied"
        elif days < 0: status = "expired"
        elif days <= window_days: status = "expiring_soon"
        else: status = "active"
        rows.append({"name": s["name"], "level": s.get("level"),
                     "certification": s.get("certification"),
                     "issued": s.get("issued"), "expires": exp.isoformat() if exp else None,
                     "days_until_expiry": days, "status": status})
    rows.sort(key=lambda r: (r["expires"] is None, r["expires"] or ""))
    counts = {k: sum(1 for r in rows if r["status"] == k)
              for k in ("expired", "expiring_soon", "active", "no_expiry_supplied")}
    return {"window_days": window_days, "counts": counts, "skills": rows,
            "note": "only skills/certifications Erik entered; absence here means not entered, not that he lacks them",
            "empty_state": None if rows else EMPTY.format(what="skills/certifications")}
