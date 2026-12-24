"""Post-incident review (PIR), lessons export, Markdown case report.

Lessons use the fleet shape shared by Agent Learning Core and the
project-memory datapack:
    {id, title, broke, fix, guardrail, agent, source_experience_ids}
plus tags. Export is a plain JSON document the operator can feed to
either system; nothing here writes into them directly.

A missing review is reported unavailable - root causes and lessons are
never invented from a timeline.
"""
from __future__ import annotations

import hashlib

from .cases import case_metrics, case_summary
from .io_utils import InputError, norm_ts, reject_secrets

AGENT = "incident-response-agent"


def set_review(case: dict, root_cause="", what_worked="", what_failed="",
               action_items=None, reviewed_at=None, reviewer="") -> dict:
    reject_secrets(root_cause, what_worked, what_failed)
    items = []
    for raw in action_items or []:
        if isinstance(raw, dict):
            title = str(raw.get("title", "")).strip()
            owner, due = str(raw.get("owner", "")), raw.get("due")
        else:  # "title|owner|due" (owner/due optional)
            parts = [p.strip() for p in str(raw).split("|")]
            title = parts[0] if parts else ""
            owner = parts[1] if len(parts) > 1 else ""
            due = parts[2] if len(parts) > 2 else None
        if not title:
            raise InputError("action item needs a title "
                             "(format: 'title|owner|YYYY-MM-DD')")
        reject_secrets(title)
        items.append({"title": title, "owner": owner,
                      "due": str(due) if due else None,
                      "status": "open"})
    if not (root_cause or what_worked or what_failed or items):
        raise InputError("review needs at least one of --root-cause, "
                         "--what-worked, --what-failed, --action")
    review = {"root_cause": str(root_cause),
              "what_worked": str(what_worked),
              "what_failed": str(what_failed),
              "action_items": items,
              "reviewed_at": norm_ts(reviewed_at),
              "reviewer": str(reviewer)}
    case["review"] = review
    return review


def _lesson(case: dict, title: str, broke: str, fix: str,
            guardrail: str) -> dict:
    digest = hashlib.sha1(
        f"{AGENT}:{case.get('id')}:{title}".encode()).hexdigest()[:8]
    return {"id": f"lesson-{digest}", "title": title[:120],
            "broke": broke, "fix": fix, "guardrail": guardrail,
            "agent": AGENT,
            "source_experience_ids": [case.get("id")],
            "tags": ["incident-response", str(case.get("severity", ""))]}


def lessons_for_case(case: dict) -> dict:
    review = case.get("review")
    if not review:
        return {"case_id": case.get("id"), "available": False,
                "reason": "no post-incident review recorded; lessons are "
                          "not invented from the timeline",
                "lessons": []}
    lessons = []
    title = case.get("title", case.get("id"))
    if review.get("what_failed") or review.get("root_cause"):
        lessons.append(_lesson(
            case, f"IR lesson: {title}",
            broke=review.get("what_failed") or review.get("root_cause"),
            fix=(review.get("root_cause")
                 or "See post-incident review action items."),
            guardrail=("Before closing a similar case, verify the failed "
                       "control is fixed and record evidence of the check.")))
    for item in review.get("action_items", []):
        lessons.append(_lesson(
            case, f"IR action: {item['title']}",
            broke=(review.get("what_failed")
                   or f"Gap found in post-incident review of {title}."),
            fix=item["title"] + (f" (owner: {item['owner']})"
                                 if item.get("owner") else "")
                + (f", due {item['due']}" if item.get("due") else ""),
            guardrail=("Track this action to completion; re-open the case "
                       "review if it slips past its due date.")))
    return {"case_id": case.get("id"), "available": True,
            "lessons": lessons}


def export_lessons(cases: list[dict], fmt: str = "lessons") -> dict:
    if fmt not in ("lessons", "datapack"):
        raise InputError("--format must be lessons or datapack")
    per_case = [lessons_for_case(c) for c in cases]
    lessons = [lesson for r in per_case for lesson in r["lessons"]]
    if fmt == "datapack":
        # project-memory datapack shape: only lessons filled; the other
        # kinds are present-but-empty, never fabricated.
        return {"standards": [], "decisions": [], "lessons": lessons,
                "conventions": [],
                "unavailable_cases": [r["case_id"] for r in per_case
                                      if not r["available"]]}
    return {"available": bool(lessons), "lesson_count": len(lessons),
            "lessons": lessons,
            "unavailable_cases": [{"case_id": r["case_id"],
                                   "reason": r["reason"]}
                                  for r in per_case if not r["available"]]}


def _fmt_metric(m: dict) -> str:
    if m["available"]:
        return f"{m['value_hours']} h ({m['basis']})"
    return f"unavailable - {m['reason']}"


def render_case_report(case: dict, synthetic: bool = False) -> str:
    s = case_summary(case)
    m = s["metrics"]
    lines = [f"# Incident case {s['id']}: {s['title']}", ""]
    if synthetic:
        lines += ["> SYNTHETIC SAMPLE DATA - not a real incident.", ""]
    lines += [
        f"- Severity: {s['severity']}  |  Phase: {s['phase']}  |  "
        f"Asset: {s['asset'] or 'unavailable'}  |  "
        f"Owner: {s['owner'] or 'unavailable'}",
        f"- Occurred: {s['occurred_at'] or 'unavailable'}  |  "
        f"Detected: {s['detected_at'] or 'unavailable'}  |  "
        f"Contained: {s['contained_at'] or 'unavailable'}",
        f"- Recovered: {s['recovered_at'] or 'unavailable'}  |  "
        f"Closed: {s['closed_at'] or 'unavailable'}",
        "", "## Metrics",
        f"- MTTD: {_fmt_metric(m['mttd'])}",
        f"- MTTC: {_fmt_metric(m['mttc'])}",
        f"- MTTR: {_fmt_metric(m['mttr'])}",
        "", "## Timeline",
    ]
    if s["timeline"]:
        lines += [f"- {e['timestamp']} [{e['phase']}] {e['note']}"
                  + (f" ({e['actor']})" if e.get("actor") else "")
                  for e in s["timeline"]]
    else:
        lines.append("- unavailable: no timeline entries recorded")
    ver = s["evidence"]["verification"]
    lines += ["", "## Evidence register",
              f"- Entries: {ver['entries']}  |  Hash chain valid: "
              f"{ver['valid']}  |  Head: {ver['head_hash'] or 'unavailable'}"]
    lines += [f"- PROBLEM seq {p['seq']}: {p['problem']}"
              for p in ver["problems"]]
    cont = s["containment"]
    lines += ["", "## Containment checklist"]
    if cont["available"]:
        lines.append(f"- Latest run {cont['latest_run_at'] or 'undated'}: "
                     f"{cont['completion_basis']} "
                     f"({cont['completion_pct']}%), "
                     f"blocked: {cont['blocked_items'] or 'none'}, "
                     f"pending: {cont['pending_items'] or 'none'}")
    else:
        lines.append(f"- unavailable: {cont['reason']}")
    lines += ["", "## Communications log"]
    if s["comms"]:
        lines += [f"- {c['at'] or 'undated'} [{c['channel']}] "
                  f"to {c['audience'] or 'unspecified'}: {c['summary']}"
                  for c in s["comms"]]
    else:
        lines.append("- unavailable: no comms entries recorded")
    lines += ["", "## Post-incident review"]
    review = case.get("review")
    if review:
        lines += [f"- Root cause: {review['root_cause'] or 'unavailable'}",
                  f"- What worked: {review['what_worked'] or 'unavailable'}",
                  f"- What failed: {review['what_failed'] or 'unavailable'}"]
        lines += [f"- Action: {a['title']} (owner: "
                  f"{a['owner'] or 'unassigned'}, due: "
                  f"{a['due'] or 'unavailable'}, {a['status']})"
                  for a in review["action_items"]]
    else:
        lines.append("- unavailable: no post-incident review recorded")
    lines += ["", "---",
              "Defensive record-keeping for authorized systems only. "
              "Evidence chain is tamper-evident, not tamper-proof "
              "(no signing key/external anchor)."]
    return "\n".join(lines) + "\n"
