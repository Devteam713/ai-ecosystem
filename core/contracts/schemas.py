"""Shared request/result schemas used by apps, agents, and orchestrator.

These are plain data shapes, not gateway validation (which lives in
core/model_gateway/contracts.py). The gateway remains the authority on
whether a request is well-formed and authorized.
"""

from __future__ import annotations

import time
from dataclasses import dataclass, field


@dataclass
class TaskRecord:
    """One task's lifecycle record (in-memory in apps/api)."""

    task_id: str
    status: str  # submitted | running | completed | failed | awaiting_review | approved | rejected
    request: dict = field(default_factory=dict)
    result: dict | None = None
    error_code: str | None = None
    error_message: str | None = None
    created_at: float = field(default_factory=time.time)

    def to_dict(self) -> dict:
        return {
            "task_id": self.task_id,
            "status": self.status,
            "request": self.request,
            "result": self.result,
            "error_code": self.error_code,
            "error_message": self.error_message,
            "created_at": self.created_at,
        }

    @classmethod
    def from_dict(cls, data: dict) -> "TaskRecord":
        return cls(
            task_id=data["task_id"],
            status=data.get("status", "submitted"),
            request=data.get("request", {}),
            result=data.get("result"),
            error_code=data.get("error_code"),
            error_message=data.get("error_message"),
            created_at=data.get("created_at", time.time()),
        )
