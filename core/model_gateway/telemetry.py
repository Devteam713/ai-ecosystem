"""Telemetry: routing decisions and timings, metadata only.

Telemetry NEVER records prompt, message, response, or other content —
neither in memory nor in JSONL output. Recorded fields are ids, group,
deployment, operation, timings, outcome, and error codes. Any
content-bearing keys passed to ``record`` are stripped defensively.
When a JSONL path is given, every event is also appended to that file
(shared with the dashboard via the data dir).
"""

from __future__ import annotations

import json
import time

from core.store.store import append_jsonl, sanitize as _store_sanitize

_CONTENT_KEYS = {"messages", "prompt", "content", "output", "response", "text"}


def _sanitize(event: dict) -> dict:
    return {k: v for k, v in event.items() if k not in _CONTENT_KEYS}


class Telemetry:
    def __init__(self, jsonl_path: str | None = None) -> None:
        self._events: list[dict] = []
        self.jsonl_path = jsonl_path

    def record(self, event: dict) -> dict:
        entry = _sanitize(dict(event))
        entry.setdefault("timestamp", time.time())
        self._events.append(entry)
        if self.jsonl_path is not None:
            append_jsonl(self.jsonl_path, entry)
        return entry

    def record_routing(self, request, group: str, deployment_id: str | None = None) -> dict:
        return self.record(
            {
                "event": "routed",
                "request_id": request.request_id,
                "task_id": request.task_id,
                "agent_id": request.agent_id,
                "operation": request.operation,
                "group": group,
                "deployment_id": deployment_id,
            }
        )

    def record_completion(
        self,
        request,
        outcome: str,
        duration_ms: float,
        error_code: str | None = None,
        attempts: int | None = None,
    ) -> dict:
        return self.record(
            {
                "event": "completed" if outcome == "ok" else "failed",
                "request_id": request.request_id,
                "task_id": request.task_id,
                "agent_id": request.agent_id,
                "operation": request.operation,
                "outcome": outcome,
                "duration_ms": duration_ms,
                "error_code": error_code,
                "attempts": attempts,
            }
        )

    def events(self) -> list[dict]:
        return list(self._events)

    def append_jsonl(self, path: str) -> None:
        """Append recorded metadata events as JSONL. Metadata only."""
        with open(path, "a", encoding="utf-8") as handle:
            for event in self._events:
                handle.write(json.dumps(_sanitize(event), sort_keys=True) + "\n")

    def clear(self) -> None:
        self._events.clear()
