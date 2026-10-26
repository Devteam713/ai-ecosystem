"""Model artifact registry.

Artifacts persist as JSON under ``artifacts/`` inside the shared data
directory, with an ``index.json`` mapping (name, version) -> path.
The artifact file itself holds the trained model parameters; the index
holds metadata only.
"""

from __future__ import annotations

import json
import os

from core.store.store import atomic_write_json, read_json, resolve_data_dir


class ArtifactRegistry:
    def __init__(self, data_dir: str | None = None) -> None:
        self._artifacts: dict[tuple, dict] = {}
        self.data_dir = resolve_data_dir(data_dir) if data_dir else None
        self.artifacts_dir = (
            os.path.join(self.data_dir, "artifacts") if self.data_dir else None
        )
        self.index_path = (
            os.path.join(self.artifacts_dir, "index.json") if self.artifacts_dir else None
        )
        if self.index_path is not None:
            for key, record in read_json(self.index_path, {}).items():
                name, version = key.split("\x00")
                self._artifacts[(name, version)] = record

    def _save_index(self) -> None:
        if self.index_path is None:
            return
        index = {f"{name}\x00{version}": record for (name, version), record in self._artifacts.items()}
        atomic_write_json(self.index_path, index)

    def register(
        self,
        name: str,
        version: str,
        metrics: dict | None = None,
        path: str | None = None,
        artifact: dict | None = None,
    ) -> dict:
        record = {"name": name, "version": version, "metrics": dict(metrics or {}), "path": path}
        if artifact is not None and self.artifacts_dir is not None:
            artifact_path = os.path.join(self.artifacts_dir, f"{name}-{version}.json")
            atomic_write_json(artifact_path, artifact)
            record["path"] = artifact_path
        self._artifacts[(name, version)] = record
        self._save_index()
        return record

    def load_artifact(self, name: str, version: str) -> dict | None:
        record = self.get(name, version)
        if record is None or not record.get("path"):
            return None
        if not os.path.exists(record["path"]):
            return None
        with open(record["path"], encoding="utf-8") as handle:
            return json.load(handle)

    def get(self, name: str, version: str) -> dict | None:
        return self._artifacts.get((name, version))

    def list(self) -> list[dict]:
        return list(self._artifacts.values())
