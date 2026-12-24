"""Ingest HR data the user supplies: one JSON file with sections, or an
employees-only CSV/JSON list.

JSON shape (every section optional; absent sections are reported
unavailable downstream, never invented):
{
  "synthetic": true,                      // label sample data
  "employees": [{"employee_id","name","email","phone","department",
                 "title","manager_id","location","start_date",
                 "end_date","status","pto_balance_days"}],
  "pto_requests": [{"request_id","employee_id","start_date","end_date",
                    "days","status","type"}],
  "reviews": [{"employee_id","cycle","due_date","completed_date",
               "rating","status"}],
  "training": [{"employee_id","course","completed_date","expiry_date"}],
  "onboarding_tasks": [{"employee_id","task","due_date",
                        "completed_date","status"}],
  "policies": [{"policy_id","name","version"}],
  "policy_acknowledgments": [{"employee_id","policy_id",
                              "acknowledged_date"}]
}
A bare JSON list, or a CSV, is treated as employees only.
Dates are ISO (YYYY-MM-DD); a few common formats also parse.
"""
from __future__ import annotations

import csv
import json
import re
from dataclasses import dataclass, field
from datetime import date, datetime
from pathlib import Path

SECTIONS = ("employees", "pto_requests", "reviews", "training",
            "onboarding_tasks", "policies", "policy_acknowledgments")

ALIASES = {
    "employee_id": ("employee_id", "id", "emp_id", "staff_id"),
    "name": ("name", "full_name", "employee_name"),
    "email": ("email", "work_email", "email_address"),
    "phone": ("phone", "phone_number", "mobile"),
    "department": ("department", "dept", "team"),
    "title": ("title", "job_title", "role", "position"),
    "manager_id": ("manager_id", "manager", "supervisor_id"),
    "location": ("location", "office", "site"),
    "start_date": ("start_date", "hire_date", "hired", "joined"),
    "end_date": ("end_date", "termination_date", "terminated", "left"),
    "status": ("status", "employment_status"),
    "pto_balance_days": ("pto_balance_days", "pto_balance",
                         "vacation_balance_days", "leave_balance_days"),
}


class IngestError(ValueError):
    pass


def parse_date(value):
    if value in (None, ""):
        return None
    if isinstance(value, date):
        return value
    text = str(value).strip()
    for fmt in ("%Y-%m-%d", "%Y/%m/%d", "%m/%d/%Y", "%d/%m/%Y",
                "%Y-%m-%dT%H:%M:%S"):
        try:
            return datetime.strptime(text[:19] if "T" in text else text,
                                     fmt).date()
        except ValueError:
            continue
    return None


def parse_number(value):
    if value in (None, ""):
        return None
    if isinstance(value, (int, float)):
        return float(value)
    try:
        return float(str(value).strip().replace(",", ""))
    except ValueError:
        return None


def mask_email(value):
    if not value:
        return None
    text = str(value).strip()
    if "@" not in text:
        return "***"
    local, domain = text.split("@", 1)
    return f"{local[:1]}***@{domain}" if local else f"***@{domain}"


def mask_phone(value):
    if not value:
        return None
    digits = re.sub(r"\D", "", str(value))
    return f"***-***-{digits[-4:]}" if len(digits) >= 4 else "***"


@dataclass
class HRData:
    sections: dict = field(default_factory=dict)  # name -> list[dict]
    synthetic: bool = False
    source: str = ""
    parse_errors: int = 0

    def rows(self, section):
        return self.sections.get(section)

    def employees(self):
        return self.sections.get("employees") or []

    def employee_map(self):
        return {e["employee_id"]: e for e in self.employees()
                if e.get("employee_id")}

    def coverage(self):
        present = {s: len(self.sections[s]) for s in SECTIONS
                   if s in self.sections}
        missing = [s for s in SECTIONS if s not in self.sections]
        emp_fields = sorted({k for e in self.employees() for k, v in e.items()
                             if v not in (None, "")})
        return {
            "source": self.source,
            "synthetic_sample": self.synthetic,
            "sections_present": present,
            "sections_missing": missing,
            "employee_fields_present": emp_fields,
            "parse_errors": self.parse_errors,
            "note": "Missing sections/fields are reported unavailable, "
                    "never invented. Emails/phones are masked in output.",
        }


def _norm_header(h):
    return re.sub(r"[^a-z0-9]+", "_", str(h).strip().lower()).strip("_")


def _canonical_employee(raw, errors):
    by_norm = {_norm_header(k): v for k, v in raw.items()}
    emp = {}
    for canon, aliases in ALIASES.items():
        for alias in aliases:
            if alias in by_norm and by_norm[alias] not in (None, ""):
                emp[canon] = by_norm[alias]
                break
    for f in ("start_date", "end_date"):
        if f in emp:
            parsed = parse_date(emp[f])
            if parsed is None:
                errors[0] += 1
            emp[f] = parsed.isoformat() if parsed else None
    if "pto_balance_days" in emp:
        emp["pto_balance_days"] = parse_number(emp["pto_balance_days"])
    if emp.get("employee_id") is not None:
        emp["employee_id"] = str(emp["employee_id"])
    if emp.get("manager_id") is not None:
        emp["manager_id"] = str(emp["manager_id"])
    # Status derived only from explicit fields: an end_date in the record
    # means terminated unless a status says otherwise.
    if not emp.get("status"):
        emp["status"] = "terminated" if emp.get("end_date") else "active"
    emp["status"] = str(emp["status"]).strip().lower()
    return emp


def _clean_rows(rows, date_fields, errors):
    out = []
    for raw in rows:
        if not isinstance(raw, dict):
            errors[0] += 1
            continue
        row = {_norm_header(k): v for k, v in raw.items()}
        for f in date_fields:
            if row.get(f) not in (None, ""):
                parsed = parse_date(row[f])
                if parsed is None:
                    errors[0] += 1
                row[f] = parsed.isoformat() if parsed else None
        for f in ("employee_id", "manager_id", "policy_id", "request_id"):
            if row.get(f) is not None:
                row[f] = str(row[f])
        if row.get("status") is not None:
            row["status"] = str(row["status"]).strip().lower()
        out.append(row)
    return out


DATE_FIELDS = {
    "pto_requests": ("start_date", "end_date"),
    "reviews": ("due_date", "completed_date"),
    "training": ("completed_date", "expiry_date"),
    "onboarding_tasks": ("due_date", "completed_date"),
    "policies": (),
    "policy_acknowledgments": ("acknowledged_date",),
}


def load_hr(path) -> HRData:
    p = Path(path)
    if not p.exists():
        raise IngestError(f"file not found: {path}")
    errors = [0]
    suffix = p.suffix.lower()
    if suffix == ".csv":
        text = p.read_text(encoding="utf-8-sig")
        synthetic = any(line.strip().upper().startswith("# SYNTHETIC")
                        for line in text.splitlines()[:5])
        lines = [ln for ln in text.splitlines()
                 if not ln.strip().startswith("#")]
        if not lines:
            raise IngestError("empty CSV file")
        try:
            dialect = csv.Sniffer().sniff("\n".join(lines[:5]),
                                          delimiters=",;\t|")
        except csv.Error:
            dialect = csv.excel
        reader = csv.DictReader(lines, dialect=dialect)
        employees = [_canonical_employee(r, errors) for r in reader]
        return HRData({"employees": employees}, synthetic, str(p), errors[0])
    if suffix in (".json", ""):
        try:
            data = json.loads(p.read_text(encoding="utf-8-sig"))
        except json.JSONDecodeError as e:
            raise IngestError(f"invalid JSON: {e}") from e
        if isinstance(data, list):
            employees = [_canonical_employee(r, errors) for r in data
                         if isinstance(r, dict)]
            return HRData({"employees": employees}, False, str(p), errors[0])
        if not isinstance(data, dict):
            raise IngestError("JSON must be an object with sections or a "
                              "list of employees")
        synthetic = bool(data.get("synthetic") or data.get("_synthetic"))
        sections = {}
        for section in SECTIONS:
            raw = data.get(section)
            if raw is None:
                continue
            if not isinstance(raw, list):
                raise IngestError(f"section '{section}' must be a list")
            if section == "employees":
                sections[section] = [_canonical_employee(r, errors)
                                     for r in raw if isinstance(r, dict)]
            else:
                sections[section] = _clean_rows(raw, DATE_FIELDS[section],
                                                errors)
        unknown = sorted(set(data) - set(SECTIONS)
                         - {"synthetic", "_synthetic", "as_of", "label"})
        if not sections:
            raise IngestError(
                f"no known sections found; expected any of {list(SECTIONS)}"
                + (f"; got {sorted(data)}" if unknown else ""))
        return HRData(sections, synthetic, str(p), errors[0])
    raise IngestError(f"unsupported file type '{suffix}'; use .json or .csv")


def unavailable(reason):
    return {"available": False, "value": None, "reason": reason}
