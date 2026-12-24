"""Employee directory/records. Emails and phones are ALWAYS masked in
output; raw contact details never leave the ingest layer."""
from __future__ import annotations

from collections import Counter

from .ingest import mask_email, mask_phone, unavailable


def public_employee(emp):
    return {
        "employee_id": emp.get("employee_id"),
        "name": emp.get("name"),
        "email_masked": mask_email(emp.get("email")),
        "phone_masked": mask_phone(emp.get("phone")),
        "department": emp.get("department"),
        "title": emp.get("title"),
        "manager_id": emp.get("manager_id"),
        "location": emp.get("location"),
        "start_date": emp.get("start_date"),
        "end_date": emp.get("end_date"),
        "status": emp.get("status"),
    }


def is_active(emp):
    return emp.get("status") not in ("terminated", "inactive", "left")


def directory(data, search=None, department=None, include_terminated=False):
    if data.rows("employees") is None:
        return unavailable("no 'employees' section in the supplied data")
    rows = data.employees()
    if not include_terminated:
        rows = [e for e in rows if is_active(e)]
    if department:
        rows = [e for e in rows
                if (e.get("department") or "").lower() == department.lower()]
    if search:
        needle = search.lower()
        rows = [e for e in rows if needle in " ".join(
            str(e.get(f) or "") for f in
            ("name", "title", "department", "location",
             "employee_id")).lower()]
    rows = sorted(rows, key=lambda e: (e.get("department") or "",
                                       e.get("name") or ""))
    return {
        "available": True,
        "count": len(rows),
        "filters": {"search": search, "department": department,
                    "include_terminated": include_terminated},
        "by_department": dict(Counter(e.get("department") or "unknown"
                                      for e in rows).most_common()),
        "by_status": dict(Counter(e.get("status") or "unknown"
                                  for e in rows).most_common()),
        "employees": [public_employee(e) for e in rows],
        "pii_note": "emails/phones masked; raw values are not output",
    }
