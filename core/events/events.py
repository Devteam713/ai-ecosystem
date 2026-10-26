"""Task lifecycle events.

Event types: submitted, started, approved, completed, failed, flagged,
rejected, released, skipped. Content-bearing metadata keys are stripped
defensively on emit, so events are metadata-only even if a caller passes
content by mistake. When a JSONL path is given, every event is also
appended to that file (shared with the dashboard via the data dir).
"""

from __future__ import annotations

import time
import uuid
from dataclasses import dataclass, field

from core.store.store import append_jsonl, sanitize

EVENT_TYPES = (
    "submitted",
    "started",
    "approved",
    "completed",
    "failed",
    "flagged",
    "rejected",
    "released",
    "skipped",
)


@dataclass
class TaskEvent:
    event_id: str
    task_id: str
    event_type: str
    timestamp: float
    metadata: dict = field(default_factory=dict)


class EventEmitter:
    """Event emitter with optional JSONL persistence."""

    def __init__(self, jsonl_path: str | None = None) -> None:
        self._events: list[TaskEvent] = []
        self.jsonl_path = jsonl_path

    def emit(self, task_id: str, event_type: str, metadata: dict | None = None) -> TaskEvent:
        if event_type not in EVENT_TYPES:
            raise ValueError(f"unknown event type {event_type!r}")
        event = TaskEvent(
            event_id=uuid.uuid4().hex,
            task_id=task_id,
            event_type=event_type,
            timestamp=time.time(),
            metadata=sanitize(dict(metadata or {})),
        )
        self._events.append(event)
        if self.jsonl_path is not None:
            append_jsonl(
                self.jsonl_path,
                {
                    "event_id": event.event_id,
                    "task_id": event.task_id,
                    "event_type": event.event_type,
                    "timestamp": event.timestamp,
                    "metadata": event.metadata,
                },
            )
        return event

    def events_for(self, task_id: str) -> list[TaskEvent]:
        return [e for e in self._events if e.task_id == task_id]

    def all(self) -> list[TaskEvent]:
        return list(self._events)

    def clear(self) -> None:
        self._events.clear()
