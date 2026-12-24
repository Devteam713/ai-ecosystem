"""Meeting prep brief from supplied notes (Markdown/text, local file).

Extractive only: title, attendees, purpose, agenda, open questions,
action items and blockers are pulled from the notes as written. A
section the notes do not contain is unavailable with a reason -- the
brief never invents attendees, agenda items or decisions.
"""
from __future__ import annotations

import re
from pathlib import Path

from .store import WorkspaceError

HEADING = re.compile(r"^#{1,6}\s+(.*\S)\s*$")
BULLET = re.compile(r"^\s*[-*+]\s+(.*\S)\s*$")
CHECKBOX = re.compile(r"^\s*[-*+]\s+\[( |x|X)\]\s+(.*\S)\s*$")
SECTION_KEYS = {
    "agenda": "agenda", "topics": "agenda",
    "purpose": "purpose", "goal": "purpose", "objective": "purpose",
    "attendees": "attendees", "participants": "attendees",
    "questions": "open_questions", "open questions": "open_questions",
    "actions": "action_items", "action items": "action_items",
    "next steps": "action_items",
    "blockers": "blockers", "risks": "blockers", "risks/blockers": "blockers",
    "decisions": "decisions_noted",
}


def _split(value):
    return [v.strip() for v in re.split(r"[,;]", value) if v.strip()]


def meeting_prep(path) -> dict:
    p = Path(path)
    try:
        text = p.read_text(encoding="utf-8")
    except OSError as e:
        raise WorkspaceError(f"cannot read notes file: {e}")
    synthetic = "synthetic" in text.lower()[:500]
    title = None
    fields = {"attendees": [], "purpose": None, "agenda": [],
              "open_questions": [], "action_items": [], "blockers": [],
              "decisions_noted": []}
    section = None
    for line in text.splitlines():
        stripped = line.strip()
        m = HEADING.match(line)
        if m:
            heading = m.group(1).strip()
            if title is None:
                title = heading
                section = None
                continue
            section = SECTION_KEYS.get(heading.lower().rstrip(":"))
            continue
        low = stripped.lower()
        if low.startswith("attendees:") or low.startswith("participants:"):
            fields["attendees"] += _split(stripped.split(":", 1)[1])
            continue
        if low.startswith("purpose:") or low.startswith("goal:"):
            fields["purpose"] = stripped.split(":", 1)[1].strip() or fields["purpose"]
            continue
        cb = CHECKBOX.match(line)
        if cb:
            fields["action_items"].append(
                {"item": cb.group(2), "done": cb.group(1).lower() == "x"})
            continue
        if low.startswith(("action:", "todo:", "todo ")):
            fields["action_items"].append(
                {"item": stripped.split(":", 1)[-1].strip(), "done": False})
            continue
        b = BULLET.match(line)
        content = b.group(1) if b else stripped
        if not content:
            continue
        if section == "attendees" and b:
            fields["attendees"] += _split(content)
        elif section == "purpose" and fields["purpose"] is None:
            fields["purpose"] = content
        elif section in ("agenda", "blockers", "decisions_noted") and b:
            fields[section].append(content)
        elif section == "open_questions" and b:
            fields["open_questions"].append(content)
        elif section == "action_items" and b:
            fields["action_items"].append({"item": content, "done": False})
        elif content.endswith("?") and section is None:
            fields["open_questions"].append(content)

    def avail(value, name):
        return value if value else {
            "available": False,
            "reason": f"no {name} found in the supplied notes - unavailable, not invented"}

    open_actions = [a for a in fields["action_items"] if not a["done"]]
    return {
        "source_file": str(p),
        "synthetic_sample": synthetic,
        "data_label": ("SYNTHETIC SAMPLE NOTES - generated example"
                       if synthetic else "user-supplied notes file"),
        "title": avail(title, "title heading"),
        "attendees": avail(fields["attendees"], "attendees"),
        "purpose": avail(fields["purpose"], "purpose"),
        "agenda": avail(fields["agenda"], "agenda"),
        "open_questions": avail(fields["open_questions"], "open questions"),
        "action_items": avail(fields["action_items"], "action items"),
        "open_action_items": len(open_actions),
        "blockers": avail(fields["blockers"], "blockers/risks"),
        "decisions_noted": avail(fields["decisions_noted"], "decisions"),
        "prep_checklist": (
            [f"Review agenda item: {a}" for a in fields["agenda"]] +
            [f"Prepare an answer or owner for: {q}"
             for q in fields["open_questions"]] +
            [f"Check status before the meeting: {a['item']}"
             for a in open_actions] +
            [f"Have an update on blocker: {b}" for b in fields["blockers"]]
        ) or [{"available": False,
               "reason": "notes contain no agenda, questions, actions or "
                         "blockers to build a checklist from"}],
        "method": "extractive parse of the supplied notes only; nothing added",
    }
