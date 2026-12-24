"""Data catalog + lineage, persisted as one JSON file.

Writes take an exclusive flock and land via temp-file + fsync + os.replace
(atomic). Mutations reload under the lock so concurrent writers merge
instead of clobbering. Same durability pattern as Project Memory Agent.
"""
from __future__ import annotations

import fcntl
import json
import os
import re
import tempfile
from collections import deque
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path

from .readers import DataError, detect_format

SCHEMA_VERSION = 1
ACCESS_POLICIES = {"public", "internal", "restricted"}
_NAME = re.compile(r"^[A-Za-z0-9_.-]+$")


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


class Catalog:
    def __init__(self, path: str, data: dict):
        self.path = str(path)
        self.data = data

    # -- persistence ---------------------------------------------------
    @classmethod
    def load(cls, path: str) -> "Catalog":
        p = Path(path)
        if not p.is_file():
            return cls(path, {"schema_version": SCHEMA_VERSION, "version": 0,
                              "created": _now(), "datasets": {}, "lineage": []})
        try:
            data = json.loads(p.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as e:
            raise DataError(f"catalog {path} is unreadable/corrupt: {e}") from e
        if not isinstance(data, dict):
            raise DataError(f"catalog {path}: root must be a JSON object")
        if data.get("schema_version", SCHEMA_VERSION) > SCHEMA_VERSION:
            raise DataError(f"catalog {path}: schema_version "
                            f"{data['schema_version']} is newer than supported "
                            f"{SCHEMA_VERSION}")
        data.setdefault("datasets", {})
        data.setdefault("lineage", [])
        data.setdefault("version", 0)
        return cls(path, data)

    @contextmanager
    def _locked(self):
        lock_path = self.path + ".lock"
        Path(self.path).parent.mkdir(parents=True, exist_ok=True)
        with open(lock_path, "a+") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            try:
                # Reload under lock: merge with any concurrent writer.
                fresh = Catalog.load(self.path)
                self.data = fresh.data
                yield
            finally:
                fcntl.flock(lock, fcntl.LOCK_UN)

    def _save_locked(self):
        self.data["version"] = int(self.data.get("version", 0)) + 1
        directory = str(Path(self.path).parent)
        fd, tmp = tempfile.mkstemp(dir=directory, suffix=".tmp")
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as f:
                json.dump(self.data, f, indent=2, sort_keys=True)
                f.write("\n")
                f.flush()
                os.fsync(f.fileno())
            os.replace(tmp, self.path)
        except BaseException:
            try:
                os.unlink(tmp)
            except OSError:
                pass
            raise

    # -- datasets --------------------------------------------------------
    def register(self, name: str, path: str, owner: str = "", tags=None,
                 access_policy: str = "internal", description: str = "",
                 fmt: str | None = None, table: str | None = None,
                 replace: bool = False) -> dict:
        if not _NAME.match(name or ""):
            raise DataError(f"invalid dataset name {name!r} "
                            "(letters, digits, _ . - only)")
        if access_policy not in ACCESS_POLICIES:
            raise DataError(f"access_policy must be one of {sorted(ACCESS_POLICIES)}")
        resolved = Path(path).expanduser().resolve()
        if not resolved.is_file():
            raise DataError(f"dataset file not found: {path}")
        fmt = detect_format(str(resolved), fmt)
        record = {
            "name": name, "path": str(resolved), "format": fmt,
            "table": table, "owner": owner or "", "tags": list(tags or []),
            "access_policy": access_policy, "description": description or "",
            "registered_at": _now(),
        }
        with self._locked():
            if name in self.data["datasets"] and not replace:
                raise DataError(f"dataset {name!r} already registered "
                                "(pass --replace to overwrite)")
            self.data["datasets"][name] = record
            self._save_locked()
        return record

    def get(self, name: str) -> dict:
        try:
            return self.data["datasets"][name]
        except KeyError:
            known = sorted(self.data["datasets"])
            raise DataError(f"unknown dataset {name!r}; registered: {known}") from None

    def list_datasets(self) -> list[dict]:
        return [self.data["datasets"][k] for k in sorted(self.data["datasets"])]

    def check_access(self, name: str, actor: str) -> dict:
        """Local policy gate (not authentication): restricted datasets are
        readable only by their named owner actor."""
        rec = self.get(name)
        if rec["access_policy"] == "restricted" and actor != rec["owner"]:
            raise DataError(
                f"dataset {name!r} is restricted to owner {rec['owner']!r}; "
                f"actor {actor!r} denied (local policy gate, not auth)")
        return rec

    # -- lineage ---------------------------------------------------------
    def add_lineage(self, source: str, transform: str, output: str,
                    note: str = "") -> dict:
        for label, v in (("source", source), ("transform", transform),
                         ("output", output)):
            if not (v or "").strip():
                raise DataError(f"lineage {label} must be non-empty")
        edge = {"source": source, "transform": transform, "output": output,
                "note": note or "", "recorded_at": _now()}
        with self._locked():
            if edge not in [{k: e.get(k) for k in edge} for e in self.data["lineage"]]:
                self.data["lineage"].append(edge)
            self._save_locked()
        return edge

    def lineage(self, name: str) -> dict:
        edges = self.data["lineage"]
        def walk(start, key_from, key_to):
            seen, order, q = {start}, [], deque([start])
            while q:
                node = q.popleft()
                for e in edges:
                    if e[key_from] == node and e[key_to] not in seen:
                        seen.add(e[key_to])
                        order.append(e[key_to])
                        q.append(e[key_to])
            return order
        return {
            "dataset": name,
            "upstream": walk(name, "output", "source"),
            "downstream": walk(name, "source", "output"),
            "edges": [e for e in edges if name in (e["source"], e["output"])],
        }
