"""Experience log: append-only JSONL per agent, plus feedback overrides.

The experience log itself is never rewritten. Later feedback for an
experience is appended to feedback.jsonl and merged on read (latest wins),
so the original record and every correction both stay auditable.
"""
from __future__ import annotations

import uuid
from pathlib import Path

from .store import (LearnCoreError, agent_dir, append_jsonl, ensure_agent_dir,
                    now_iso, parse_iso, read_jsonl)

OUTCOMES = ("success", "fail", "partial")
_DEFAULT_FEEDBACK = {"success": 1.0, "partial": 0.0, "fail": -1.0}


def _check_score(score, field="feedback") -> float:
    try:
        score = float(score)
    except (TypeError, ValueError) as e:
        raise LearnCoreError(f"{field} must be a number in [-1, 1]") from e
    if not -1.0 <= score <= 1.0:
        raise LearnCoreError(f"{field} must be in [-1, 1], got {score}")
    return score


def log_experience(home, agent: str, task: str, outcome: str,
                   feedback: float | None = None, notes: str = "",
                   metrics: dict | None = None,
                   timestamp: str | None = None) -> dict:
    """Append one experience. feedback defaults from outcome if omitted
    (success=1, partial=0, fail=-1) and is labeled as defaulted."""
    if outcome not in OUTCOMES:
        raise LearnCoreError(f"outcome must be one of {OUTCOMES}, got {outcome!r}")
    if not str(task).strip():
        raise LearnCoreError("task must be non-empty")
    if metrics is not None and not isinstance(metrics, dict):
        raise LearnCoreError("metrics must be a dict")
    ts = timestamp or now_iso()
    parse_iso(ts)  # validate
    defaulted = feedback is None
    record = {
        "id": uuid.uuid4().hex[:12],
        "agent": agent,
        "task": str(task),
        "outcome": outcome,
        "feedback": _DEFAULT_FEEDBACK[outcome] if defaulted
                    else _check_score(feedback),
        "feedback_defaulted": defaulted,
        "notes": str(notes or ""),
        "metrics": metrics or {},
        "timestamp": ts,
    }
    append_jsonl(ensure_agent_dir(home, agent) / "experiences.jsonl", record)
    return record


def record_feedback(home, agent: str, score: float,
                    experience_id: str | None = None, notes: str = "",
                    timestamp: str | None = None) -> dict:
    """Append a feedback override for an experience (most recent if no id)."""
    experiences = read_experiences(home, agent, apply_feedback=False)
    if not experiences:
        raise LearnCoreError(f"agent {agent!r} has no experiences to rate")
    if experience_id is None:
        target = experiences[-1]
    else:
        match = [e for e in experiences if e["id"] == experience_id]
        if not match:
            raise LearnCoreError(
                f"no experience {experience_id!r} for agent {agent!r}")
        target = match[0]
    ts = timestamp or now_iso()
    parse_iso(ts)
    record = {
        "experience_id": target["id"], "agent": agent,
        "score": _check_score(score, "score"), "notes": str(notes or ""),
        "timestamp": ts,
    }
    append_jsonl(ensure_agent_dir(home, agent) / "feedback.jsonl", record)
    return record


def read_experiences(home, agent: str, apply_feedback: bool = True) -> list[dict]:
    """Experiences in timestamp order (insertion order breaks ties), with
    the latest feedback override merged in as effective `feedback`."""
    d = agent_dir(home, agent)
    rows = read_jsonl(d / "experiences.jsonl")
    if apply_feedback:
        overrides: dict[str, dict] = {}
        for fb in read_jsonl(d / "feedback.jsonl"):
            overrides[fb["experience_id"]] = fb  # latest wins
        merged = []
        for row in rows:
            fb = overrides.get(row["id"])
            if fb:
                row = {**row, "feedback": fb["score"],
                       "feedback_defaulted": False,
                       "feedback_notes": fb.get("notes", "")}
            merged.append(row)
        rows = merged
    rows.sort(key=lambda r: parse_iso(r["timestamp"]))
    return rows


def summarize(experiences: list[dict]) -> dict:
    """Count, strict success rate, mean feedback. Empty -> nulls, not zeros
    dressed up as measurements."""
    n = len(experiences)
    if n == 0:
        return {"count": 0, "success_rate": None, "mean_feedback": None,
                "outcomes": {o: 0 for o in OUTCOMES}}
    outcomes = {o: sum(1 for e in experiences if e["outcome"] == o)
                for o in OUTCOMES}
    return {
        "count": n,
        "success_rate": round(outcomes["success"] / n, 4),
        "mean_feedback": round(
            sum(e["feedback"] for e in experiences) / n, 4),
        "outcomes": outcomes,
    }
