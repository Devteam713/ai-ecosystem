"""Lesson extraction/storage.

Lessons use a shape compatible-ish with the project-memory datapack:
{id, title, broke, fix, guardrail, agent, source_experience_ids}.

Extraction is TEMPLATE-based (no LLM, no inference): a failed or
low-feedback experience becomes a lesson whose text quotes the recorded
task/notes. That is deliberate honesty — the template cannot know the real
root cause, so `fix`/`guardrail` are review prompts, not claimed causes.
Dedupe is token-overlap (Jaccard) similarity against existing lessons;
a near-duplicate merges its source experience id instead of duplicating.
"""
from __future__ import annotations

import hashlib
import re

from .experience import read_experiences
from .store import agent_dir, ensure_agent_dir, now_iso, read_json, write_json

_STOP = {"the", "a", "an", "on", "of", "to", "in", "for", "and", "or",
         "with", "task", "ended", "feedback", "avoid", "failure", "failed"}


def tokens(text: str) -> set[str]:
    return {t for t in re.findall(r"[a-z0-9]+", str(text).lower())
            if t not in _STOP and len(t) > 2}


def similarity(a: str, b: str) -> float:
    ta, tb = tokens(a), tokens(b)
    if not ta or not tb:
        return 0.0
    return len(ta & tb) / len(ta | tb)


def _lesson_path(home, agent):
    return agent_dir(home, agent) / "lessons.json"


def read_lessons(home, agent: str) -> list[dict]:
    data = read_json(_lesson_path(home, agent), {"lessons": []})
    return data.get("lessons", []) if isinstance(data, dict) else data


def _save_lessons(home, agent, lessons):
    ensure_agent_dir(home, agent)
    write_json(_lesson_path(home, agent), {"agent": agent, "lessons": lessons})


def add_lesson(home, agent: str, title: str, broke: str, fix: str,
               guardrail: str, source_experience_ids: list[str] | None = None,
               dedupe_threshold: float = 0.6) -> tuple[dict, bool]:
    """Add a lesson, or merge into a near-duplicate. Returns (lesson, created)."""
    lessons = read_lessons(home, agent)
    probe = f"{title} {broke}"
    for lesson in lessons:
        if similarity(probe, f"{lesson['title']} {lesson['broke']}") \
                >= dedupe_threshold:
            for sid in source_experience_ids or []:
                if sid not in lesson["source_experience_ids"]:
                    lesson["source_experience_ids"].append(sid)
            lesson["updated_at"] = now_iso()
            _save_lessons(home, agent, lessons)
            return lesson, False
    lesson = {
        "id": "lesson-" + hashlib.sha1(
            f"{agent}:{title}".encode()).hexdigest()[:8],
        "title": title, "broke": broke, "fix": fix, "guardrail": guardrail,
        "agent": agent,
        "source_experience_ids": list(source_experience_ids or []),
        "created_at": now_iso(), "updated_at": now_iso(),
    }
    lessons.append(lesson)
    _save_lessons(home, agent, lessons)
    return lesson, True


def extract_lessons(home, agent: str, feedback_threshold: float = -0.3,
                    dedupe_threshold: float = 0.6) -> dict:
    """Extract template lessons from fail / low-feedback experiences that
    are not already a source of an existing lesson."""
    experiences = read_experiences(home, agent)
    known_sources = {sid for lesson in read_lessons(home, agent)
                     for sid in lesson["source_experience_ids"]}
    created, merged, skipped = [], [], 0
    for exp in experiences:
        if exp["outcome"] != "fail" and exp["feedback"] > feedback_threshold:
            continue
        if exp["id"] in known_sources:
            skipped += 1
            continue
        task = exp["task"]
        detail = exp.get("notes") or exp.get("feedback_notes") or ""
        lesson, was_created = add_lesson(
            home, agent,
            title=f"Avoid repeat failure: {task}"[:120],
            broke=(f"Task '{task}' ended {exp['outcome']} "
                   f"(feedback {exp['feedback']})."
                   + (f" Notes: {detail}" if detail else "")),
            fix=(f"Review what differed on '{task}' before retrying; "
                 "template extraction does not know the root cause — "
                 "record the real cause in notes/feedback."),
            guardrail=(f"Before '{task}', verify preconditions and check "
                       "this lesson; log outcome + feedback after."),
            source_experience_ids=[exp["id"]],
            dedupe_threshold=dedupe_threshold)
        (created if was_created else merged).append(lesson)
        known_sources.add(exp["id"])
    return {"agent": agent, "created": created, "merged_into_existing": merged,
            "skipped_already_sourced": skipped,
            "total_lessons": len(read_lessons(home, agent))}
