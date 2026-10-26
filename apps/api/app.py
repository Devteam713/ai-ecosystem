"""Sentenial-X API.

Provides task submission and in-memory task status tracking.
Model execution must pass through the shared model gateway.
"""

from __future__ import annotations

from datetime import datetime, timezone
from threading import Lock
from typing import Any
from uuid import uuid4

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field


app = FastAPI(
    title="Sentenial-X API",
    description="Policy-governed task submission for the Sentenial-X AI ecosystem.",
    version="0.1.0",
)


class TaskRequest(BaseModel):
    """Request to submit a task to the model gateway."""

    task: str = Field(min_length=1, max_length=200)
    input: str = Field(min_length=1, max_length=20_000)
    context: dict[str, Any] = Field(default_factory=dict)


class TaskRecord(BaseModel):
    """Public task status representation."""

    task_id: str
    status: str
    created_at: str
    result: Any | None = None
    error: str | None = None


# Development-only storage. Restarting the process loses all task records.
_tasks: dict[str, TaskRecord] = {}
_lock = Lock()


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _get_gateway() -> Any:
    """Return the configured gateway instance.

    TODO: Connect this factory to the actual gateway initialization
    in core/model_gateway/service.py. Do not create a parallel execution
    path or bypass gateway policy.
    """
    raise NotImplementedError(
        "Wire _get_gateway() to the project's configured model gateway."
    )


def _execute_task(request: TaskRequest) -> Any:
    """Execute through the shared gateway after its interface is verified.

    Replace this placeholder with the real gateway call. Keep policy,
    routing, adapter selection, response validation, and telemetry inside
    the shared gateway service.
    """
    gateway = _get_gateway()

    # TODO: Call the actual gateway method using its real request contract.
    # Do not guess the method name or pass an unvalidated payload.
    raise NotImplementedError(
        f"Gateway execution is not wired for task: {request.task}"
    )


@app.get("/health")
def health() -> dict[str, str]:
    """Report API process health, not model-provider or storage readiness."""
    return {"status": "ok"}


@app.post("/tasks", response_model=TaskRecord, status_code=202)
def submit_task(request: TaskRequest) -> TaskRecord:
    """Create a task record and submit it through the model gateway.

    Execution is synchronous in this starter implementation despite the
    HTTP 202 response. Use a real background queue before claiming that
    execution is asynchronous.
    """
    task_id = str(uuid4())

    record = TaskRecord(
        task_id=task_id,
        status="queued",
        created_at=_utc_now(),
    )

    with _lock:
        _tasks[task_id] = record

    try:
        result = _execute_task(request)
        completed = record.model_copy(
            update={"status": "completed", "result": result}
        )
    except NotImplementedError:
        with _lock:
            _tasks.pop(task_id, None)
        raise HTTPException(
            status_code=503,
            detail="Model gateway is not configured.",
        )
    except Exception:
        failed = record.model_copy(
            update={
                "status": "failed",
                "error": "Task execution failed.",
            }
        )
        with _lock:
            _tasks[task_id] = failed
        raise HTTPException(
            status_code=502,
            detail="Task execution failed.",
        )

    with _lock:
        _tasks[task_id] = completed

    return completed


@app.get("/tasks/{task_id}", response_model=TaskRecord)
def get_task_status(task_id: str) -> TaskRecord:
    """Return the current in-memory status for a task."""
    with _lock:
        record = _tasks.get(task_id)

    if record is None:
        raise HTTPException(status_code=404, detail="Task not found.")

    return record
    
