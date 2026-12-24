"""Curriculum: practice-task scheduler with spaced-repetition-lite.

Tasks are descriptors (typically from an agent's own test/demo suite —
learncore records them, it does not run them). Completing a task adjusts
its interval: success doubles it (cap 30d), partial grows it 1.5x,
fail resets to 1d. Next due = completion time + interval.
"""
from __future__ import annotations

import hashlib
from datetime import timedelta

from .experience import OUTCOMES
from .store import (LearnCoreError, agent_dir, ensure_agent_dir, now_iso,
                    parse_iso, read_json, write_json)

MAX_INTERVAL_DAYS = 30.0
MIN_INTERVAL_DAYS = 1.0


def _path(home, agent):
    return agent_dir(home, agent) / "curriculum.json"


def read_curriculum(home, agent: str) -> list[dict]:
    data = read_json(_path(home, agent), {"tasks": []})
    return data.get("tasks", []) if isinstance(data, dict) else data


def _save(home, agent, tasks):
    ensure_agent_dir(home, agent)
    write_json(_path(home, agent), {"agent": agent, "tasks": tasks})


def add_task(home, agent: str, title: str, suite: str = "",
             interval_days: float = 1.0, due: str | None = None) -> dict:
    if not str(title).strip():
        raise LearnCoreError("curriculum task title must be non-empty")
    interval_days = float(interval_days)
    if interval_days <= 0:
        raise LearnCoreError("interval_days must be > 0")
    tasks = read_curriculum(home, agent)
    task_id = "task-" + hashlib.sha1(
        f"{agent}:{suite}:{title}".encode()).hexdigest()[:8]
    for task in tasks:
        if task["id"] == task_id:
            return task  # idempotent re-add
    due_iso = due or now_iso()
    parse_iso(due_iso)
    task = {"id": task_id, "agent": agent, "title": title, "suite": suite,
            "interval_days": interval_days, "due": due_iso,
            "repetitions": 0, "last_completed": None, "last_outcome": None,
            "history": []}
    tasks.append(task)
    _save(home, agent, tasks)
    return task


def complete_task(home, agent: str, task_id: str, outcome: str,
                  completed_at: str | None = None) -> dict:
    if outcome not in OUTCOMES:
        raise LearnCoreError(f"outcome must be one of {OUTCOMES}")
    tasks = read_curriculum(home, agent)
    for task in tasks:
        if task["id"] != task_id:
            continue
        when = parse_iso(completed_at or now_iso())
        old_interval = task["interval_days"]
        if outcome == "success":
            new_interval = min(MAX_INTERVAL_DAYS, old_interval * 2)
        elif outcome == "partial":
            new_interval = min(MAX_INTERVAL_DAYS, old_interval * 1.5)
        else:
            new_interval = MIN_INTERVAL_DAYS
        task["interval_days"] = round(new_interval, 4)
        task["repetitions"] += 1
        task["last_completed"] = when.isoformat(timespec="seconds")
        task["last_outcome"] = outcome
        task["due"] = (when + timedelta(days=new_interval)) \
            .isoformat(timespec="seconds")
        task["history"].append({
            "completed_at": task["last_completed"], "outcome": outcome,
            "interval_days_before": old_interval,
            "interval_days_after": task["interval_days"],
            "next_due": task["due"]})
        _save(home, agent, tasks)
        return task
    raise LearnCoreError(f"no curriculum task {task_id!r} for agent {agent!r}")


def due_tasks(home, agent: str, as_of: str | None = None) -> list[dict]:
    when = parse_iso(as_of or now_iso())
    return [t for t in read_curriculum(home, agent)
            if parse_iso(t["due"]) <= when]
