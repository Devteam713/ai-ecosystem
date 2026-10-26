"""Shared persistent stores for the ai-ecosystem.

All product-path state lives here, on disk, under one data directory
shared by the API and the dashboard:

- ``tasks.json``: task records (metadata always; request/response
  content only when the task's ``privacy.persist_content`` is true,
  otherwise redacted).
- ``workflows.json``: serialized workflow state (see orchestrator).
- ``events.jsonl``: append-only event log (sanitized, metadata only).
- ``telemetry.jsonl``: append-only telemetry log (metadata only).

Data directory resolution: explicit path first, then the
``AI_ECOSYSTEM_DATA_DIR`` environment variable, then ``data/`` at the
repo root. The directory is gitignored. Writes of whole-file JSON are
atomic (temp file + os.replace); JSONL appends are single writes.
"""

from __future__ import annotations

import json
import os
import tempfile

CONTENT_KEYS = {"messages", "prompt", "content", "output", "response", "text"}


def resolve_data_dir(explicit: str | None = None) -> str:
    if explicit:
        return os.path.abspath(explicit)
    env = os.environ.get("AI_ECOSYSTEM_DATA_DIR")
    if env:
        return os.path.abspath(env)
    here = os.path.dirname(os.path.abspath(__file__))
    return os.path.normpath(os.path.join(here, "..", "..", "data"))


def sanitize(value):
    """Recursively drop content-bearing keys (metadata-only rule)."""
    if isinstance(value, dict):
        return {
            key: sanitize(item)
            for key, item in value.items()
            if key not in CONTENT_KEYS
        }
    if isinstance(value, list):
        return [sanitize(item) for item in value]
    return value


def atomic_write_json(path: str, obj) -> None:
    directory = os.path.dirname(path)
    os.makedirs(directory, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=directory, suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            json.dump(obj, handle, indent=2, sort_keys=True)
            handle.write("\n")
        os.replace(tmp, path)
    except BaseException:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise


def append_jsonl(path: str, obj: dict) -> None:
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "a", encoding="utf-8") as handle:
        handle.write(json.dumps(obj, sort_keys=True) + "\n")


def read_jsonl(path: str) -> list[dict]:
    if not os.path.exists(path):
        return []
    rows = []
    with open(path, encoding="utf-8") as handle:
        for line in handle:
            line = line.strip()
            if not line:
                continue
            try:
                rows.append(json.loads(line))
            except ValueError:
                continue
    return rows


def read_json(path: str, default):
    if not os.path.exists(path):
        return default
    with open(path, encoding="utf-8") as handle:
        return json.load(handle)


class TaskStore:
    """Persistent task records, keyed by task_id."""

    def __init__(self, data_dir: str | None = None) -> None:
        self.data_dir = resolve_data_dir(data_dir)
        self.path = os.path.join(self.data_dir, "tasks.json")

    def put(self, record: dict) -> None:
        records = read_json(self.path, {})
        records[record["task_id"]] = record
        atomic_write_json(self.path, records)

    def get(self, task_id: str) -> dict | None:
        return read_json(self.path, {}).get(task_id)

    def all(self) -> list[dict]:
        return sorted(read_json(self.path, {}).values(), key=lambda r: r.get("created_at", 0))


class WorkflowStore:
    """Persistent serialized workflows, keyed by workflow_id."""

    def __init__(self, data_dir: str | None = None) -> None:
        self.data_dir = resolve_data_dir(data_dir)
        self.path = os.path.join(self.data_dir, "workflows.json")

    def put(self, workflow: dict) -> None:
        workflows = read_json(self.path, {})
        workflows[workflow["workflow_id"]] = workflow
        atomic_write_json(self.path, workflows)

    def get(self, workflow_id: str) -> dict | None:
        return read_json(self.path, {}).get(workflow_id)

    def all(self) -> list[dict]:
        return sorted(
            read_json(self.path, {}).values(), key=lambda w: w.get("workflow_id", "")
        )


class EventLog:
    """Append-only sanitized event log."""

    def __init__(self, data_dir: str | None = None) -> None:
        self.data_dir = resolve_data_dir(data_dir)
        self.path = os.path.join(self.data_dir, "events.jsonl")

    def append(self, event: dict) -> None:
        append_jsonl(self.path, sanitize(event))

    def all(self) -> list[dict]:
        return read_jsonl(self.path)

    def for_task(self, task_id: str) -> list[dict]:
        return [e for e in self.all() if e.get("task_id") == task_id]


class TelemetryLog:
    """Append-only sanitized telemetry log (metadata only)."""

    def __init__(self, data_dir: str | None = None) -> None:
        self.data_dir = resolve_data_dir(data_dir)
        self.path = os.path.join(self.data_dir, "telemetry.jsonl")

    def append(self, event: dict) -> None:
        append_jsonl(self.path, sanitize(event))

    def all(self) -> list[dict]:
        return read_jsonl(self.path)
