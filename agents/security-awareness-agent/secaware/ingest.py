"""Ingest user-supplied awareness-program results (JSON bundle or campaign CSV).

TRACKER ONLY: this module reads counts/results the operator supplies from an
authorized internal program. It sends nothing and creates no lures.
Missing sections/fields stay missing -> downstream marks them unavailable.
Person identifiers are masked in every output (see mask_person).
"""
from __future__ import annotations

import csv
import hashlib
import io
import json
import re
from datetime import date, datetime
from pathlib import Path

EMAIL_RE = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")


class IngestError(ValueError):
    pass


def mask_person(value) -> str:
    """Mask an identifier for reports: a***@e***.invalid#1a2b3c4d.

    The short hash suffix is stable so repeat-clicker rows can be correlated
    across campaigns without revealing the raw identifier. It is a
    pseudonym, not anonymization against someone holding the source list.
    """
    s = str(value).strip().lower()
    h = hashlib.sha256(s.encode()).hexdigest()[:8]
    if "@" in s:
        local, _, domain = s.partition("@")
        tld = domain.rsplit(".", 1)[-1] if "." in domain else "unavailable"
        return f"{local[:1] or '*'}***@{(domain[:1] or '*')}***.{tld}#{h}"
    if len(s) > 2:
        return f"{s[:2]}***#{h}"
    return f"***#{h}"


def scrub_text(value) -> str:
    """Mask any email-like strings embedded in free text (names, topics)."""
    if value is None:
        return "unavailable"
    return EMAIL_RE.sub(lambda m: mask_person(m.group(0)), str(value))


def parse_date(value):
    if value is None or value == "":
        return None
    if isinstance(value, date) and not isinstance(value, datetime):
        return value
    s = str(value).strip()
    for fmt in ("%Y-%m-%d", "%Y-%m-%dT%H:%M:%S", "%Y-%m-%d %H:%M:%S",
                "%m/%d/%Y", "%Y/%m/%d"):
        try:
            return datetime.strptime(s[:19] if "T" in s or " " in s else s,
                                     fmt).date()
        except ValueError:
            continue
    return None


def parse_count(value):
    if value is None or value == "":
        return None
    if isinstance(value, bool):
        return int(value)
    try:
        n = float(str(value).replace(",", "").strip())
    except ValueError:
        return None
    return int(n) if n == int(n) else n


def parse_bool(value):
    if isinstance(value, bool):
        return value
    if value is None or value == "":
        return None
    s = str(value).strip().lower()
    if s in ("true", "yes", "y", "1", "completed", "complete", "passed",
             "acknowledged", "clicked", "reported", "opened", "done"):
        return True
    if s in ("false", "no", "n", "0", "incomplete", "failed", "pending",
             "not_started", "overdue", "assigned"):
        return False
    return None


def _get(row, *keys):
    if not isinstance(row, dict):
        return None
    lower = {str(k).strip().lower().replace(" ", "_"): v
             for k, v in row.items()}
    for k in keys:
        if k in lower and lower[k] not in (None, ""):
            return lower[k]
    return None


SECTION_ALIASES = {
    "campaigns": ("campaigns", "simulations", "phishing_simulations",
                  "campaign_results"),
    "training": ("training", "training_records", "training_completions"),
    "policies": ("policies", "policy_acknowledgments", "acknowledgments",
                 "policy_records"),
    "calendar": ("calendar", "content_calendar", "awareness_calendar"),
}


def _norm_campaign(raw, idx):
    participants = _get(raw, "participants", "recipients", "results",
                        "participant_results") or []
    departments = _get(raw, "departments", "department_breakdown",
                       "by_department") or []
    return {
        "campaign_id": scrub_text(_get(raw, "campaign_id", "id", "name")
                                  or f"campaign-{idx + 1}"),
        "name": scrub_text(_get(raw, "name", "title")) if _get(
            raw, "name", "title") else None,
        "date": parse_date(_get(raw, "date", "sent_date", "start_date")),
        "department": _get(raw, "department", "dept"),
        "sent": parse_count(_get(raw, "sent", "sent_count", "delivered",
                                 "recipients_count")),
        "opened": parse_count(_get(raw, "opened", "opened_count", "opens")),
        "clicked": parse_count(_get(raw, "clicked", "clicked_count",
                                    "clicks", "click_count")),
        "reported": parse_count(_get(raw, "reported", "reported_count",
                                     "reports", "report_count")),
        "participants": participants if isinstance(participants, list) else [],
        "departments": departments if isinstance(departments, list) else [],
    }


def _norm_person_record(raw, kind):
    status = _get(raw, "status")
    done_date = parse_date(_get(
        raw, "completed_date", "completion_date", "acknowledged_date",
        "ack_date", "date_completed"))
    flag = parse_bool(_get(
        raw, "completed", "acknowledged", "is_completed",
        "is_acknowledged"))
    if flag is None:
        flag = parse_bool(status)
    if flag is None and done_date is not None:
        flag = True
    return {
        "person_id": _get(raw, "person_id", "employee_id", "user_id",
                          "email", "person", "employee"),
        "department": _get(raw, "department", "dept", "team"),
        "item": scrub_text(_get(raw, "course", "training", "policy",
                                "policy_name", "title", "name")
                           or "unavailable"),
        "done": flag,
        "due_date": parse_date(_get(raw, "due_date", "deadline", "due")),
        "done_date": done_date,
        "kind": kind,
    }


def _norm_calendar(raw):
    return {
        "date": parse_date(_get(raw, "date", "scheduled_date", "publish_date")),
        "topic": scrub_text(_get(raw, "topic", "title", "name")
                            or "unavailable"),
        "channel": _get(raw, "channel", "medium"),
        "audience": _get(raw, "audience", "department", "dept"),
        "status": (str(_get(raw, "status")).lower()
                   if _get(raw, "status") else None),
    }


def load_dataset(path) -> dict:
    p = Path(path)
    if not p.exists():
        raise IngestError(f"file not found: {path}")
    text = p.read_text(encoding="utf-8-sig")
    synthetic = "synthetic" in p.name.lower()
    raw = {}
    if p.suffix.lower() == ".csv":
        lines = [ln for ln in text.splitlines()
                 if not ln.lstrip().startswith("#")]
        if any("synthetic" in ln.lower() for ln in text.splitlines()
               if ln.lstrip().startswith("#")):
            synthetic = True
        rows = list(csv.DictReader(io.StringIO("\n".join(lines))))
        if not rows:
            raise IngestError("CSV has no data rows")
        raw = {"campaigns": rows}
    else:
        try:
            data = json.loads(text)
        except json.JSONDecodeError as e:
            raise IngestError(f"invalid JSON: {e}") from e
        if isinstance(data, list):
            raw = {"campaigns": data}
        elif isinstance(data, dict):
            raw = data
        else:
            raise IngestError("JSON must be an object or a list of campaigns")
        label = str(raw.get("_label") or raw.get("label")
                    or raw.get("data_label") or "")
        if raw.get("synthetic") is True or "synthetic" in label.lower():
            synthetic = True

    sections, present = {}, {}
    for canonical, aliases in SECTION_ALIASES.items():
        value = None
        for alias in aliases:
            if isinstance(raw.get(alias), list):
                value = raw[alias]
                break
        present[canonical] = value is not None
        sections[canonical] = value or []

    as_of = parse_date(raw.get("as_of")) if isinstance(raw, dict) else None
    return {
        "source": p.name,
        "synthetic": synthetic,
        "as_of_in_file": as_of,
        "present": present,
        "campaigns": [_norm_campaign(c, i)
                      for i, c in enumerate(sections["campaigns"])
                      if isinstance(c, dict)],
        "training": [_norm_person_record(r, "training")
                     for r in sections["training"] if isinstance(r, dict)],
        "policies": [_norm_person_record(r, "policy")
                     for r in sections["policies"] if isinstance(r, dict)],
        "calendar": [_norm_calendar(r) for r in sections["calendar"]
                     if isinstance(r, dict)],
    }


def coverage(ds: dict) -> dict:
    return {
        "source": ds["source"],
        "synthetic_sample": ds["synthetic"],
        "sections_present": [k for k, v in ds["present"].items() if v],
        "sections_missing": [k for k, v in ds["present"].items() if not v],
        "counts": {k: len(ds[k]) for k in
                   ("campaigns", "training", "policies", "calendar")},
        "note": "Missing sections/fields are reported unavailable, "
                "never invented. Person identifiers are masked in outputs.",
    }
