"""Project store with optional disk persistence.

When a store directory is given, projects persist as JSON (one file per
project) under ``projects/`` inside the shared data directory. ``delete``
removes a project from memory and disk, which is what retention expiry
uses so expired records actually leave the store.
"""

from __future__ import annotations

import json
import os
import time

from core.store.store import atomic_write_json, resolve_data_dir


class ProjectStore:
    def __init__(self, data_dir: str | None = None) -> None:
        self._projects: dict[str, dict] = {}
        self.data_dir = resolve_data_dir(data_dir) if data_dir else None
        self.projects_dir = (
            os.path.join(self.data_dir, "projects") if self.data_dir else None
        )
        if self.projects_dir is not None and os.path.isdir(self.projects_dir):
            for name in sorted(os.listdir(self.projects_dir)):
                if not name.endswith(".json"):
                    continue
                with open(os.path.join(self.projects_dir, name), encoding="utf-8") as handle:
                    project = json.load(handle)
                self._projects[project["project_id"]] = project

    def _save(self, project: dict) -> None:
        if self.projects_dir is not None:
            atomic_write_json(
                os.path.join(self.projects_dir, f"{project['project_id']}.json"), project
            )

    def create(self, project_id: str, name: str) -> dict:
        project = {
            "project_id": project_id,
            "name": name,
            "tasks": [],
            "created_at": time.time(),
        }
        self._projects[project_id] = project
        self._save(project)
        return project

    def add_task(self, project_id: str, task: dict) -> dict:
        project = self._projects[project_id]
        project["tasks"].append(task)
        self._save(project)
        return project

    def delete(self, project_id: str) -> bool:
        removed = self._projects.pop(project_id, None) is not None
        if self.projects_dir is not None:
            path = os.path.join(self.projects_dir, f"{project_id}.json")
            if os.path.exists(path):
                os.unlink(path)
        return removed

    def get(self, project_id: str) -> dict | None:
        return self._projects.get(project_id)

    def list_projects(self) -> list[dict]:
        return list(self._projects.values())
