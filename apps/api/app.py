"""Task API backed by the gateway service and the shared disk store.

Tasks are submitted synchronously for this local system: submit() runs
the gateway call immediately and records completed/failed. Records
persist to the shared data directory (see core/store) so the dashboard
reads the same state. Task metadata always persists; request/response
content persists ONLY when the task's ``privacy.persist_content`` is
true — otherwise the stored record keeps metadata and a redacted result.

A result flagged by the gateway input screen, or flagged for review by
the Alethia policy decision (SX-02), is held for review:
status ``awaiting_review`` with a ``flagged`` event carrying the screen
reason codes and Alethia scores (never content). A reviewer releases it (status
``completed``) or rejects it (status ``rejected``) via release()/reject().
"""

from __future__ import annotations

import os

from core.contracts.schemas import TaskRecord
from core.events.events import EventEmitter
from core.model_gateway.contracts import GatewayError
from core.model_gateway.service import GatewayService
from core.model_gateway.telemetry import Telemetry
from core.store.store import TaskStore, resolve_data_dir

_METADATA_RESULT_KEYS = (
    "request_id",
    "task_id",
    "agent_id",
    "operation",
    "model_id",
    "group",
    "deployment_id",
    "attempts",
    "duration_ms",
    "screened",
    "alethia",
)


def _persist_content(request: dict) -> bool:
    headers = request.get("headers", {}) if isinstance(request, dict) else {}
    privacy = headers.get("privacy", {}) if isinstance(headers, dict) else {}
    return bool(privacy.get("persist_content", False))


def _redacted_request(request: dict) -> dict:
    """Keep headers metadata; drop payload content entirely."""
    headers = request.get("headers", {}) if isinstance(request, dict) else {}
    return {"headers": dict(headers), "payload": None}


def _redacted_result(result: dict) -> dict:
    return {key: result.get(key) for key in _METADATA_RESULT_KEYS if key in result}


class TaskAPI:
    def __init__(
        self,
        gateway: GatewayService,
        emitter: EventEmitter | None = None,
        store: TaskStore | None = None,
        data_dir: str | None = None,
    ) -> None:
        self.gateway = gateway
        self.emitter = emitter or EventEmitter()
        self.store = store or TaskStore(data_dir)
        self._tasks: dict[str, TaskRecord] = {}

    def _persist(self, record: TaskRecord) -> None:
        stored = record.to_dict()
        if not _persist_content(record.request):
            stored["request"] = _redacted_request(record.request)
            if stored["result"] is not None:
                stored["result"] = _redacted_result(stored["result"])
        self._tasks[record.task_id] = record
        self.store.put(stored)

    def submit(self, request: dict) -> TaskRecord:
        headers = request.get("headers", {}) if isinstance(request, dict) else {}
        task_id = headers.get("task_id", "task-unknown")
        record = TaskRecord(task_id=task_id, status="running", request=request)
        self._persist(record)
        self.emitter.emit(task_id, "submitted")
        try:
            result = self.gateway.infer(request)
        except GatewayError as error:
            record.status = "failed"
            record.error_code = error.code
            record.error_message = error.message
            self._persist(record)
            self.emitter.emit(task_id, "failed", {"error_code": error.code})
            return record
        record.result = result
        screened = result.get("screened") or {}
        alethia = result.get("alethia") or {}
        alethia_decision = (alethia.get("decision") or {}).get("decision")
        # A result flagged by the gateway input screen, or flagged for
        # review by the Alethia policy decision, is held for review:
        # status ``awaiting_review`` with a ``flagged`` event carrying
        # reason codes and Alethia scores (never content). A reviewer
        # releases it (``completed``) or rejects it (``rejected``).
        if screened.get("flagged") or alethia_decision == "flag_for_review":
            record.status = "awaiting_review"
            self._persist(record)
            flagged_meta: dict = {"reasons": list(screened.get("reasons", []))}
            if alethia:
                flagged_meta["alethia_decision"] = alethia_decision
                flagged_meta["alethia_trust_score"] = (
                    alethia.get("trust_vector") or {}
                ).get("trust_score")
                flagged_meta["alethia_entropy_band"] = (
                    alethia.get("entropy") or {}
                ).get("band")
                flagged_meta["alethia_reasons"] = list(
                    (alethia.get("decision") or {}).get("reasons", [])
                )
            self.emitter.emit(task_id, "flagged", flagged_meta)
        else:
            record.status = "completed"
            self._persist(record)
            self.emitter.emit(task_id, "completed")
        return record

    def release(self, task_id: str) -> TaskRecord | None:
        """Release a held task after review: awaiting_review -> completed."""
        record = self._load(task_id)
        if record is None or record.status != "awaiting_review":
            return None
        record.status = "completed"
        self._persist(record)
        self.emitter.emit(task_id, "released")
        return record

    def reject(self, task_id: str) -> TaskRecord | None:
        """Reject a held task after review: awaiting_review -> rejected."""
        record = self._load(task_id)
        if record is None or record.status != "awaiting_review":
            return None
        record.status = "rejected"
        self._persist(record)
        self.emitter.emit(task_id, "rejected")
        return record

    def _load(self, task_id: str) -> TaskRecord | None:
        # The store is the shared state (the dashboard writes it too),
        # so always prefer the stored record over the local cache.
        stored = self.store.get(task_id)
        if stored is not None:
            record = TaskRecord.from_dict(stored)
            self._tasks[task_id] = record
            return record
        return self._tasks.get(task_id)

    def status(self, task_id: str) -> TaskRecord | None:
        return self._load(task_id)

    def list_tasks(self) -> list[TaskRecord]:
        for stored in self.store.all():
            if stored["task_id"] not in self._tasks:
                self._tasks[stored["task_id"]] = TaskRecord.from_dict(stored)
        return list(self._tasks.values())


def _default_config_dir() -> str:
    here = os.path.dirname(os.path.abspath(__file__))
    return os.path.normpath(os.path.join(here, "..", "..", "configs"))


def create_api(
    config_dir: str | None = None, data_dir: str | None = None
) -> TaskAPI:
    """Build a TaskAPI wired to the real-backend gateway and shared store.

    Telemetry and events also append to the shared data directory, so
    the dashboard renders the same live state.
    """
    resolved = resolve_data_dir(data_dir)
    telemetry = Telemetry(jsonl_path=os.path.join(resolved, "telemetry.jsonl"))
    gateway = GatewayService.from_configs(
        config_dir or _default_config_dir(), telemetry=telemetry
    )
    emitter = EventEmitter(jsonl_path=os.path.join(resolved, "events.jsonl"))
    return TaskAPI(gateway, emitter=emitter, store=TaskStore(resolved))
