"""Investigation case register + deadlines over supplied rows only.
No legal conclusions: status/deadline flags describe supplied fields."""
from __future__ import annotations
from collections import Counter
from datetime import date
from .ingest import coverage, get, mask_party, mask_pii, parse_date, unavailable

CLOSED = {"closed", "complete", "completed", "done", "resolved", "archived"}
REQ = {"case_id": ("case_id", "id"), "title": ("title", "name", "matter"),
       "status": ("status",), "opened_date": ("opened_date", "opened", "start_date"),
       "deadline": ("deadline", "due_date", "due")}

def _case(row, today):
    cid = get(row, "case_id", "id")
    status = str(get(row, "status") or "").strip().lower() or None
    opened = parse_date(get(row, "opened_date", "opened", "start_date"))
    deadline = parse_date(get(row, "deadline", "due_date", "due"))
    closed = status in CLOSED
    if deadline is None:
        due = unavailable("no deadline supplied")
        overdue = None
    else:
        days = (deadline - today).days
        due = {"value": deadline.isoformat(), "available": True,
               "days_until": days}
        overdue = bool(days < 0 and not closed)
    missing = [f for f, aliases in REQ.items() if get(row, *aliases) is None]
    return {"case_id": mask_pii(cid) if cid else None,
            "title": mask_pii(get(row, "title", "name", "matter")),
            "matter_type": mask_pii(get(row, "matter_type", "type", "category")),
            "status": status, "closed": closed,
            "opened_date": opened.isoformat() if opened else unavailable("no opened_date supplied"),
            "deadline": due, "overdue": overdue,
            "owner_masked": mask_party(get(row, "owner", "assigned_to", "handler")),
            "missing_fields": missing}

def case_register(ds, today=None):
    today = today or date.today()
    cases = [_case(r, today) for r in ds["rows"]]
    ids = [c["case_id"] for c in cases if c["case_id"]]
    dupes = sorted(i for i, n in Counter(ids).items() if n > 1)
    return {"basis": "supplied case rows only; no legal conclusions",
            "coverage": coverage(ds, REQ), "as_of": today.isoformat(),
            "case_count": len(cases),
            "status_counts": dict(Counter(c["status"] or "unavailable" for c in cases)),
            "open_count": sum(1 for c in cases if not c["closed"]),
            "closed_count": sum(1 for c in cases if c["closed"]),
            "overdue_case_ids": [c["case_id"] for c in cases if c["overdue"]],
            "duplicate_case_ids": dupes, "cases": cases}

def deadlines(ds, today=None):
    """Deadline view: overdue / due<=7d / due<=30d; missing = unavailable."""
    today = today or date.today()
    items = []
    for r in ds["rows"]:
        c = _case(r, today)
        # Allow task-style rows: task_id/task as the item identity/title.
        if not c["case_id"]:
            c["case_id"] = mask_pii(get(r, "task_id", "deadline_id"))
        if not c["title"]:
            c["title"] = mask_pii(get(r, "task", "description"))
        d = c["deadline"]
        if not d.get("available"):
            bucket = "unavailable"
        elif c["closed"]:
            bucket = "closed"
        elif d["days_until"] < 0:
            bucket = "overdue"
        elif d["days_until"] <= 7:
            bucket = "due_within_7_days"
        elif d["days_until"] <= 30:
            bucket = "due_within_30_days"
        else:
            bucket = "later"
        items.append({**c, "bucket": bucket})
    order = {"overdue": 0, "due_within_7_days": 1, "due_within_30_days": 2,
              "later": 3, "closed": 4, "unavailable": 5}
    items.sort(key=lambda x: (order[x["bucket"]],
                              x["deadline"].get("value") or "9999-12-31"))
    return {"basis": "supplied deadlines only; flags are calendar arithmetic, "
                     "not legal advice or filing conclusions",
            "coverage": coverage(ds, REQ), "as_of": today.isoformat(),
            "bucket_counts": dict(Counter(i["bucket"] for i in items)),
            "overdue": [i for i in items if i["bucket"] == "overdue"],
            "items": items}
