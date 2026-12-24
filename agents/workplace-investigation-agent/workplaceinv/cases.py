
"""Case tracker over supplied rows. Organizes records; no legal conclusions."""
from __future__ import annotations
from .ingest import get, parse_date, coverage
from .pii import mask_text

FIELDS = {"case_id": ("case_id", "id"), "title": ("title", "subject"),
          "category": ("category", "type"), "status": ("status",),
          "opened_date": ("opened_date", "opened", "start_date"),
          "closed_date": ("closed_date", "closed", "end_date"),
          "priority": ("priority",), "due_date": ("due_date", "due")}
OPEN_STATUSES = {"open", "in_progress", "in progress", "pending", "under_review", "under review"}

def case_register(ds):
    cases, skipped = [], 0
    dates = []
    for r in ds["rows"]:
        cid = get(r, *FIELDS["case_id"])
        if not cid:
            skipped += 1
            continue
        opened = parse_date(get(r, *FIELDS["opened_date"]))
        closed = parse_date(get(r, *FIELDS["closed_date"]))
        due = parse_date(get(r, *FIELDS["due_date"]))
        dates += [d for d in (opened, closed) if d]  # as_of excludes due dates
        status = str(get(r, "status") or "unspecified").strip().lower()
        cases.append({"case_id": cid, "title": mask_text(get(r, *FIELDS["title"])),
                      "category": str(get(r, *FIELDS["category"]) or "unspecified").strip().lower(),
                      "status": status,
                      "priority": str(get(r, "priority") or "unspecified").strip().lower(),
                      "_opened": opened, "_closed": closed, "_due": due})
    as_of = max(dates) if dates else None
    for c in cases:
        opened, closed, due = c.pop("_opened"), c.pop("_closed"), c.pop("_due")
        c["opened_date"] = opened.isoformat() if opened else None
        c["closed_date"] = closed.isoformat() if closed else None
        c["due_date"] = due.isoformat() if due else None
        end = closed or as_of
        if opened and end:
            c["age_days"] = {"value": (end - opened).days, "available": True,
                             "basis": "closed_date" if closed else "latest date in supplied data (as_of)"}
        else:
            c["age_days"] = {"value": None, "available": False,
                             "reason": "opened_date missing/unparsable; age not estimated"}
        c["overdue"] = bool(due and as_of and due < as_of and c["status"] in OPEN_STATUSES)
    by_status, by_category = {}, {}
    for c in cases:
        by_status[c["status"]] = by_status.get(c["status"], 0) + 1
        by_category[c["category"]] = by_category.get(c["category"], 0) + 1
    return {"coverage": coverage(ds, FIELDS), "cases": cases,
            "by_status": by_status, "by_category": by_category,
            "open_cases": sum(1 for c in cases if c["status"] in OPEN_STATUSES),
            "overdue_open_cases": [c["case_id"] for c in cases if c["overdue"]],
            "as_of": as_of.isoformat() if as_of else None,
            "skipped_rows_no_case_id": skipped,
            "note": "Supplied records only, organized as-is; no legal "
                    "conclusions, no credibility or outcome assessment."}
