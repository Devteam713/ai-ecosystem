"""Load and validate a chief-of-staff workspace JSON file.

Workspace shape (every section optional; absent sections are reported
unavailable, never filled in):

{
  "synthetic": true,                      // label sample data as synthetic
  "as_of": "2026-12-24",                  // optional default reference date
  "goals":       [{"id","title","deadline","status","important","urgent","impact"}],
  "projects":    [same, plus optional "goal_id","completed_on"],
  "decisions":   [{"id","title","decision","date","owner",
                   "follow_ups":[{"title","owner","due","status","completed_on"}]}],
  "followups":   [{"title","owner","due","status","decision_id"}],
  "delegations": [{"id","task","assignee","due","status","delegated_on",
                   "updated_on","completed_on"}]
}

Dates are ISO YYYY-MM-DD. Status values are free text; done/complete/
completed/closed/cancelled count as closed, everything else is open.
"""
from __future__ import annotations

import json
from datetime import date
from pathlib import Path

SECTIONS = ("goals", "projects", "decisions", "followups", "delegations")
CLOSED = {"done", "complete", "completed", "closed", "cancelled", "canceled"}


class WorkspaceError(ValueError):
    pass


def parse_date(value, field="date"):
    """ISO date or None. Raises WorkspaceError on a malformed non-empty value."""
    if value is None or value == "":
        return None
    try:
        return date.fromisoformat(str(value)[:10])
    except ValueError:
        raise WorkspaceError(f"invalid {field}: {value!r} (want YYYY-MM-DD)")


def is_closed(item) -> bool:
    return str(item.get("status", "")).strip().lower() in CLOSED


def load_workspace(path) -> dict:
    p = Path(path)
    try:
        raw = p.read_text(encoding="utf-8")
    except OSError as e:
        raise WorkspaceError(f"cannot read workspace file: {e}")
    try:
        data = json.loads(raw)
    except json.JSONDecodeError as e:
        raise WorkspaceError(f"workspace is not valid JSON: {e}")
    if not isinstance(data, dict):
        raise WorkspaceError("workspace JSON must be an object with "
                             "goals/projects/decisions/followups/delegations sections")
    for section in SECTIONS:
        if section in data and not isinstance(data[section], list):
            raise WorkspaceError(f"section {section!r} must be a list")
        for i, item in enumerate(data.get(section) or []):
            if not isinstance(item, dict):
                raise WorkspaceError(f"{section}[{i}] must be an object")
    data["_path"] = str(p)
    return data


def resolve_as_of(ws, as_of=None) -> date:
    """Explicit --as-of wins, then workspace as_of, then today."""
    if as_of:
        return parse_date(as_of, "--as-of")
    if ws.get("as_of"):
        return parse_date(ws["as_of"], "as_of")
    return date.today()


def is_synthetic(ws) -> bool:
    if ws.get("synthetic") is True:
        return True
    return "synthetic" in str(ws.get("label", "")).lower()


def coverage(ws) -> dict:
    counts = {s: len(ws.get(s) or []) for s in SECTIONS}
    missing = [s for s in SECTIONS if s not in ws]
    return {
        "synthetic_sample": is_synthetic(ws),
        "data_label": ("SYNTHETIC SAMPLE DATA - generated example, not Erik's "
                       "or any real operation's records"
                       if is_synthetic(ws) else "user-supplied workspace file"),
        "section_counts": counts,
        "missing_sections": missing,
        "missing_sections_note": ("sections absent from the file are unavailable, "
                                  "not zero" if missing else None),
    }


def days_until(d, as_of):
    return None if d is None else (d - as_of).days


def due_flags(due, as_of, closed=False) -> dict:
    """Overdue / due-soon flags; missing due date is unavailable, not ok."""
    if due is None:
        return {"due": None, "days_until_due": None, "overdue": None,
                "due_soon": None,
                "unavailable_reason": "no due date in the supplied data"}
    delta = (due - as_of).days
    return {"due": due.isoformat(), "days_until_due": delta,
            "overdue": (delta < 0 and not closed),
            "due_soon": (0 <= delta <= 7 and not closed),
            "unavailable_reason": None}
