"""Filesystem store: JSON/JSONL under a home directory. Stdlib only.

Layout:
    <home>/fleet.json
    <home>/agents/<agent>/experiences.jsonl   (append-only)
    <home>/agents/<agent>/feedback.jsonl      (append-only overrides)
    <home>/agents/<agent>/lessons.json
    <home>/agents/<agent>/params.json
    <home>/agents/<agent>/adaptation_audit.jsonl (append-only)
    <home>/agents/<agent>/curriculum.json
"""
from __future__ import annotations

import json
import os
import re
import tempfile
from datetime import datetime, timezone
from pathlib import Path

_AGENT_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.\-]*$")


class LearnCoreError(ValueError):
    """Clean, user-facing input/state error (CLI exit 2)."""


def default_home() -> Path:
    return Path(os.environ.get("LEARNCORE_HOME", ".learncore")).expanduser()


def resolve_home(home: str | Path | None = None) -> Path:
    return Path(home).expanduser() if home is not None else default_home()


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def parse_iso(value: str) -> datetime:
    """Parse an ISO timestamp; naive values are treated as UTC."""
    try:
        dt = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    except ValueError as e:
        raise LearnCoreError(f"invalid ISO timestamp: {value!r}") from e
    return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)


def validate_agent(agent: str) -> str:
    if not isinstance(agent, str) or not _AGENT_RE.match(agent) or ".." in agent:
        raise LearnCoreError(
            f"invalid agent name {agent!r}: use letters/digits/._- , "
            "starting with a letter or digit")
    return agent


def agent_dir(home: str | Path | None, agent: str) -> Path:
    return resolve_home(home) / "agents" / validate_agent(agent)


def ensure_agent_dir(home: str | Path | None, agent: str) -> Path:
    d = agent_dir(home, agent)
    d.mkdir(parents=True, exist_ok=True)
    return d


def read_json(path: Path, default):
    if not path.exists():
        return default
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as e:
        raise LearnCoreError(f"cannot read {path}: {e}") from e


def write_json(path: Path, data) -> None:
    """Atomic write via temp file + rename in the same directory."""
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=str(path.parent), suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2, sort_keys=True)
            f.write("\n")
        os.replace(tmp, path)
    except BaseException:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise


def append_jsonl(path: Path, record: dict) -> dict:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as f:
        f.write(json.dumps(record, sort_keys=True) + "\n")
    return record


def read_jsonl(path: Path) -> list[dict]:
    if not path.exists():
        return []
    rows = []
    for i, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        line = line.strip()
        if not line:
            continue
        try:
            rows.append(json.loads(line))
        except json.JSONDecodeError as e:
            raise LearnCoreError(f"corrupt JSONL at {path}:{i}: {e}") from e
    return rows
