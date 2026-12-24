"""Supervisor state file: task queue + recorded test runs.

This is the ONLY thing the supervisor writes (besides an explicit
--out report). Agent directories are never modified.
"""
from __future__ import annotations

import json
import os
import tempfile
from datetime import datetime, timezone
from pathlib import Path

STATUSES = ("pending", "in_progress", "blocked", "done", "failed")
PRIORITIES = ("low", "normal", "high", "critical")
DEFAULT_STATE = ".supervisor-state.json"


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


class State:
    def __init__(self, path: str | Path = DEFAULT_STATE):
        self.path = Path(path).expanduser()
        if self.path.is_file():
            data = json.loads(self.path.read_text(encoding="utf-8"))
            if not isinstance(data, dict):
                raise ValueError(f"state file is not a JSON object: {self.path}")
        else:
            data = {}
        self.tasks: list[dict] = data.get("tasks", [])
        self.runs: dict = data.get("runs", {})
        self.next_id: int = data.get("next_id", len(self.tasks) + 1)

    def save(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        payload = {"tasks": self.tasks, "runs": self.runs,
                   "next_id": self.next_id}
        fd, tmp = tempfile.mkstemp(dir=str(self.path.parent),
                                   suffix=".tmp")
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as fh:
                json.dump(payload, fh, indent=2)
            os.replace(tmp, self.path)
        except BaseException:
            if os.path.exists(tmp):
                os.unlink(tmp)
            raise

    # -- task queue -----------------------------------------------------
    def add_task(self, title: str, assignee: str | None = None,
                 priority: str = "normal",
                 due: str | None = None) -> dict:
        if not title or not title.strip():
            raise ValueError("task title must not be empty")
        if priority not in PRIORITIES:
            raise ValueError(f"priority must be one of {PRIORITIES}")
        task = {"id": f"T-{self.next_id:03d}", "title": title.strip(),
                "assignee": assignee, "priority": priority,
                "status": "pending", "due": due,
                "created_at": now_iso(), "updated_at": now_iso(),
                "history": [{"at": now_iso(), "event": "created",
                             "assignee": assignee}]}
        self.next_id += 1
        self.tasks.append(task)
        self.save()
        return task

    def _find(self, task_id: str) -> dict:
        for t in self.tasks:
            if t["id"] == task_id:
                return t
        raise ValueError(f"unknown task id: {task_id}")

    def assign(self, task_id: str, agent: str) -> dict:
        if not agent or not agent.strip():
            raise ValueError("assignee must not be empty")
        t = self._find(task_id)
        t["assignee"] = agent.strip()
        t["updated_at"] = now_iso()
        t["history"].append({"at": now_iso(), "event": "assigned",
                             "assignee": t["assignee"]})
        self.save()
        return t

    def set_status(self, task_id: str, status: str) -> dict:
        if status not in STATUSES:
            raise ValueError(f"status must be one of {STATUSES}")
        t = self._find(task_id)
        t["status"] = status
        t["updated_at"] = now_iso()
        t["history"].append({"at": now_iso(), "event": "status",
                             "status": status})
        self.save()
        return t

    def list_tasks(self, status: str | None = None,
                   assignee: str | None = None) -> list[dict]:
        if status is not None and status not in STATUSES:
            raise ValueError(f"status must be one of {STATUSES}")
        return [t for t in self.tasks
                if (status is None or t["status"] == status)
                and (assignee is None or t["assignee"] == assignee)]

    def queue_summary(self) -> dict:
        by_status = {s: 0 for s in STATUSES}
        for t in self.tasks:
            by_status[t["status"]] += 1
        return {"total": len(self.tasks), "by_status": by_status,
                "unassigned_open": sum(
                    1 for t in self.tasks
                    if not t["assignee"]
                    and t["status"] not in ("done", "failed"))}

    # -- recorded runs --------------------------------------------------
    def record_run(self, agent: str, result: dict) -> None:
        self.runs[agent] = {"last_run": now_iso(), **result}
        self.save()
