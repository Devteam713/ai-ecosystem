
"""Interview-notes register, masked. Organizes supplied notes only."""
from __future__ import annotations
from .ingest import get, parse_date, coverage
from .pii import mask_name, mask_text

FIELDS = {"interview_id": ("interview_id", "id"), "case_id": ("case_id",),
          "interviewee": ("interviewee", "name", "person"), "role": ("role",),
          "interviewer": ("interviewer",), "date": ("date", "interview_date"),
          "notes_summary": ("notes_summary", "notes", "summary"),
          "follow_up": ("follow_up", "followup")}
YES = {"yes", "y", "true", "1", "required", "due"}

def interview_register(ds):
    items, skipped = [], 0
    for r in ds["rows"]:
        iid = get(r, *FIELDS["interview_id"])
        if not iid:
            skipped += 1
            continue
        d = parse_date(get(r, *FIELDS["date"]))
        follow = str(get(r, *FIELDS["follow_up"]) or "").strip().lower() in YES
        items.append({"interview_id": iid, "case_id": get(r, "case_id"),
                      "interviewee_masked": mask_name(get(r, *FIELDS["interviewee"])),
                      "role": str(get(r, "role") or "unspecified").strip().lower(),
                      "interviewer_masked": mask_name(get(r, "interviewer")),
                      "date": d.isoformat() if d else None,
                      "date_available": d is not None,
                      "notes_summary_masked": mask_text(get(r, *FIELDS["notes_summary"])),
                      "follow_up": follow})
    by_role = {}
    for i in items:
        by_role[i["role"]] = by_role.get(i["role"], 0) + 1
    return {"coverage": coverage(ds, FIELDS), "interviews": items,
            "by_role": by_role,
            "follow_ups_due": [i["interview_id"] for i in items if i["follow_up"]],
            "undated": [i["interview_id"] for i in items if not i["date_available"]],
            "skipped_rows_no_interview_id": skipped,
            "note": "Names masked to initials; emails/phones/ID-like numbers "
                    "redacted from notes. Register organizes supplied notes; "
                    "it does not assess credibility."}
