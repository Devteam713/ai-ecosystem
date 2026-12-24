"""Health records / administration over user-supplied JSON. Local only.

Records register (conditions/medications/allergies as entered by the
user), appointments, medication schedule + adherence log, lab-result
trends vs USER-SUPPLIED reference ranges only, coverage register,
provider directory, document inventory, PII masking for reports.

This is record-keeping ONLY: no medical advice, diagnosis, treatment,
or interpretation of any value. Missing fields are unavailable and
named, never invented. PII (member ids, phone, email) is masked in
every report this module produces.
"""
from __future__ import annotations
import json, re
from datetime import date, timedelta
from pathlib import Path

DISCLAIMER = ("Record-keeping only: not medical advice, diagnosis, or "
              "treatment. Values are shown as entered by the user; lab "
              "flags are arithmetic comparisons against user-supplied "
              "reference ranges only, with no interpretation.")

def load_json(path):
    p = Path(path)
    if not p.exists(): raise ValueError(f"file not found: {path}")
    return json.loads(p.read_text(encoding="utf-8"))

def section(data, key):
    """Section list from a dict input; a bare list is itself."""
    if isinstance(data, list): return data
    v = data.get(key) or []
    if not isinstance(v, list): raise ValueError(f"{key} must be a list")
    return v

# --- PII masking -----------------------------------------------------
def mask_member_id(value):
    """Keep only the last 4 characters: 'SYN-123456789' -> '***6789'."""
    if value is None: return None
    s = str(value)
    return "***" + s[-4:] if len(s) > 4 else "***"

def mask_phone(value):
    """Keep only the last 4 digits: '555-010-1234' -> '***-***-1234'."""
    if value is None: return None
    digits = re.sub(r"\D", "", str(value))
    return "***-***-" + digits[-4:] if len(digits) >= 4 else "***"

def mask_email(value):
    """'jane.doe@example.com' -> 'j***@example.com'."""
    if value is None: return None
    s = str(value)
    if "@" not in s: return "***"
    local, domain = s.split("@", 1)
    return (local[:1] + "***@" + domain) if local else "***@" + domain

_EMAIL_RE = re.compile(r"[\w.+-]+@[\w-]+\.[\w.]+")
_PHONE_RE = re.compile(r"(?<!\d)(?:\+?1[\s.-]?)?\(?\d{3}\)?[\s.-]\d{3}[\s.-]\d{4}(?!\d)")

def mask_text(text):
    """Mask emails and phone numbers embedded in free text."""
    if text is None: return None
    text = _EMAIL_RE.sub(lambda m: mask_email(m.group(0)), str(text))
    return _PHONE_RE.sub(lambda m: mask_phone(m.group(0)), text)

# --- records register ------------------------------------------------
def records_summary(data) -> dict:
    conds, meds, allergies = (section(data, "conditions"),
                              section(data, "medications"),
                              section(data, "allergies"))
    return {
        "disclaimer": DISCLAIMER,
        "conditions": {"count": len(conds), "records": [
            {"name": c.get("name"), "status_as_entered": c.get("status"),
             "noted_date": c.get("noted_date")} for c in conds]},
        "medications": {"count": len(meds), "records": [
            {"name": m.get("name"), "dose_as_entered": m.get("dose"),
             "schedule_times": m.get("schedule_times"),
             "doses_per_day": m.get("doses_per_day"),
             "start_date": m.get("start_date"),
             "end_date": m.get("end_date")} for m in meds]},
        "allergies": {"count": len(allergies), "records": [
            {"substance": a.get("substance"),
             "reaction_as_entered": a.get("reaction"),
             "severity_as_entered": a.get("severity")} for a in allergies],
            "missing_reaction": [a.get("substance") for a in allergies
                                 if not a.get("reaction")]},
        "note": "records shown exactly as entered by the user; nothing inferred",
    }

# --- appointments ----------------------------------------------------
def appointment_report(appointments, as_of=None, within_days=30) -> dict:
    ref = date.fromisoformat(as_of) if as_of else date.today()
    rows, no_date = [], []
    for a in appointments:
        if not a.get("date"):
            no_date.append(a.get("id") or a.get("provider") or "unnamed"); continue
        d = date.fromisoformat(a["date"])
        days = (d - ref).days
        status = str(a.get("status") or "unknown").lower()
        rows.append({
            "id": a.get("id"), "provider": a.get("provider"),
            "type": a.get("type"), "date": a["date"], "time": a.get("time"),
            "location": a.get("location"), "status": status,
            "days_until": days,
            "upcoming_within_window": 0 <= days <= within_days
                and status not in ("completed", "cancelled", "canceled"),
            # scheduled but already past: needs a status update, flagged
            "overdue": days < 0 and status in ("scheduled", "confirmed"),
            "past": days < 0})
    rows.sort(key=lambda x: x["days_until"])
    reminders = [r for r in rows if r["upcoming_within_window"]]
    overdue = [r for r in rows if r["overdue"]]
    return {"as_of": ref.isoformat(), "within_days": within_days,
            "appointment_count": len(appointments),
            "reminders_upcoming": reminders,
            "reminder_count": len(reminders),
            "overdue_scheduled_past": overdue,
            "overdue_count": len(overdue),
            "all_sorted": rows,
            "missing_date": no_date,
            "note": "overdue = still marked scheduled/confirmed but date "
                    "has passed; update the record, nothing is rescheduled"}

# --- medication adherence --------------------------------------------
def _doses_per_day(med):
    times = med.get("schedule_times")
    if isinstance(times, list) and times: return len(times)
    dpd = med.get("doses_per_day")
    return int(dpd) if dpd else None

def adherence_report(medications, log, start=None, end=None) -> dict:
    """Scheduled doses (schedule x active days in period) vs taken log.

    Period defaults to the log's own min/max dates. A medication with
    no schedule is unavailable (named, excluded), never assumed.
    """
    log_dates = [e["date"] for e in log if e.get("date")]
    if start is None: start = min(log_dates) if log_dates else None
    if end is None: end = max(log_dates) if log_dates else None
    if start is None or end is None:
        return {"available": False,
                "reason": "no adherence log dates supplied; period unavailable",
                "disclaimer": DISCLAIMER}
    s, e = date.fromisoformat(start), date.fromisoformat(end)
    if e < s: raise ValueError("end date is before start date")
    names = {str(m.get("name") or "").strip().lower() for m in medications}
    taken, missed, unknown = {}, {}, 0
    for entry in log:
        if not entry.get("date"): continue
        d = date.fromisoformat(entry["date"])
        if not (s <= d <= e): continue
        key = str(entry.get("medication") or "").strip().lower()
        if key not in names: unknown += 1; continue
        bucket = taken if entry.get("taken") else missed
        bucket[key] = bucket.get(key, 0) + 1
    rows, unavailable = [], []
    tot_sched = tot_taken = tot_missed = 0
    for med in medications:
        name = med.get("name")
        dpd = _doses_per_day(med)
        if dpd is None:
            unavailable.append(name); continue
        active_start = max(s, date.fromisoformat(med["start_date"])) \
            if med.get("start_date") else s
        active_end = min(e, date.fromisoformat(med["end_date"])) \
            if med.get("end_date") else e
        days = max(0, (active_end - active_start).days + 1)
        scheduled = days * dpd
        key = str(name or "").strip().lower()
        t, m = taken.get(key, 0), missed.get(key, 0)
        tot_sched += scheduled; tot_taken += t; tot_missed += m
        rows.append({"medication": name, "doses_per_day": dpd,
                     "active_days_in_period": days,
                     "scheduled_doses": scheduled, "taken_logged": t,
                     "missed_logged": m,
                     "unrecorded_doses": scheduled - t - m,
                     "adherence_pct": round(t / scheduled * 100, 1)
                         if scheduled else None,
                     "log_exceeds_schedule": t + m > scheduled})
    return {"available": True, "period_start": s.isoformat(),
            "period_end": e.isoformat(),
            "period_days": (e - s).days + 1,
            "medications": rows,
            "scheduled_doses_total": tot_sched,
            "taken_logged_total": tot_taken,
            "missed_logged_total": tot_missed,
            "unrecorded_doses_total": tot_sched - tot_taken - tot_missed,
            "adherence_pct": round(tot_taken / tot_sched * 100, 1)
                if tot_sched else None,
            "adherence_covers": f"{len(rows)} of {len(medications)} medications",
            "unavailable_no_schedule": unavailable,
            "unknown_medication_log_entries": unknown,
            "note": "taken/scheduled from the user's own log; unrecorded "
                    "doses are neither assumed taken nor missed",
            "disclaimer": DISCLAIMER}

# --- lab results -----------------------------------------------------
def lab_trends(labs) -> dict:
    """Trend per test; flag vs the USER-SUPPLIED range on each result.

    Flags are arithmetic only (below/within/above the supplied range,
    or range_not_supplied). No interpretation or diagnosis language.
    """
    by_test = {}
    for r in labs:
        by_test.setdefault(r.get("test") or "unnamed", []).append(r)
    tests, flagged, with_range = [], 0, 0
    for test in sorted(by_test):
        rows = []
        for r in sorted(by_test[test], key=lambda x: x.get("date") or ""):
            lo, hi, val = (r.get("reference_low"), r.get("reference_high"),
                           r.get("value"))
            if val is None:
                flag = "value_not_supplied"
            elif lo is None and hi is None:
                flag = "range_not_supplied"
            elif lo is not None and float(val) < float(lo):
                flag = "below_user_supplied_range"
            elif hi is not None and float(val) > float(hi):
                flag = "above_user_supplied_range"
            else:
                flag = "within_user_supplied_range"
            if flag in ("below_user_supplied_range",
                        "above_user_supplied_range"): flagged += 1
            if flag != "range_not_supplied" and val is not None: with_range += 1
            rows.append({"date": r.get("date"), "value": val,
                         "unit": r.get("unit"),
                         "reference_low": lo, "reference_high": hi,
                         "flag": flag})
        vals = [float(r["value"]) for r in rows if r["value"] is not None]
        change = round(vals[-1] - vals[0], 4) if len(vals) >= 2 else None
        tests.append({
            "test": test, "result_count": len(rows), "results": rows,
            "first_value": vals[0] if vals else None,
            "latest_value": vals[-1] if vals else None,
            "change_first_to_latest": change,
            "change_pct": round(change / vals[0] * 100, 1)
                if change is not None and vals[0] else None})
    return {"test_count": len(tests), "result_count": len(labs),
            "tests": tests,
            "out_of_user_supplied_range_count": flagged,
            "flag_covers": f"{with_range} of {len(labs)} results "
                           "(rest had no user-supplied range or value)",
            "note": "flags compare each value only to the reference range "
                    "supplied with it; no interpretation is made",
            "disclaimer": DISCLAIMER}

# --- coverage / providers / documents --------------------------------
def coverage_summary(coverage) -> dict:
    return {"plan_count": len(coverage), "plans": [
        {"plan": c.get("plan"), "insurer": c.get("insurer"),
         "member_id_masked": mask_member_id(c.get("member_id")),
         "group_id_masked": mask_member_id(c.get("group_id")),
         "effective_date": c.get("effective_date"),
         "end_date": c.get("end_date"),
         "phone_masked": mask_phone(c.get("phone"))} for c in coverage],
        "note": "member/group ids and phone masked in reports"}

def provider_directory(providers) -> dict:
    return {"provider_count": len(providers), "providers": [
        {"name": p.get("name"), "specialty_as_entered": p.get("specialty"),
         "clinic": p.get("clinic"),
         "phone_masked": mask_phone(p.get("phone")),
         "email_masked": mask_email(p.get("email"))} for p in providers],
        "note": "contact details masked in reports"}

def document_inventory(documents) -> dict:
    by_type = {}
    for d in documents:
        t = str(d.get("type") or "unknown").lower()
        by_type[t] = by_type.get(t, 0) + 1
    return {"document_count": len(documents), "by_type": by_type,
            "documents": [
                {"name": d.get("name"), "type": d.get("type"),
                 "date": d.get("date"),
                 "location_reference": mask_text(d.get("location"))}
                for d in documents],
            "missing_location": [d.get("name") for d in documents
                                 if not d.get("location")],
            "missing_date": [d.get("name") for d in documents
                             if not d.get("date")],
            "note": "inventory of references only; documents are not read, "
                    "copied, or uploaded"}

def summary_report(data, as_of=None, within_days=30) -> dict:
    """Full masked summary over one input dict."""
    return {"disclaimer": DISCLAIMER,
            "records": records_summary(data),
            "appointments": appointment_report(
                section(data, "appointments"), as_of=as_of,
                within_days=within_days),
            "coverage": coverage_summary(section(data, "coverage")),
            "providers": provider_directory(section(data, "providers")),
            "documents": document_inventory(section(data, "documents"))}
