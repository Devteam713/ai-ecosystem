"""Session store with optional disk persistence.

When a store directory is given, sessions persist as JSON (one file per
session) under ``sessions/`` inside the shared data directory. ``delete``
removes a session from memory and disk, which is what retention expiry
uses so expired records actually leave the store.
"""

from __future__ import annotations

import json
import os
import time

from core.store.store import atomic_write_json, resolve_data_dir


class SessionStore:
    def __init__(self, data_dir: str | None = None) -> None:
        self._sessions: dict[str, dict] = {}
        self.data_dir = resolve_data_dir(data_dir) if data_dir else None
        self.sessions_dir = (
            os.path.join(self.data_dir, "sessions") if self.data_dir else None
        )
        if self.sessions_dir is not None and os.path.isdir(self.sessions_dir):
            for name in sorted(os.listdir(self.sessions_dir)):
                if not name.endswith(".json"):
                    continue
                with open(os.path.join(self.sessions_dir, name), encoding="utf-8") as handle:
                    session = json.load(handle)
                self._sessions[session["session_id"]] = session

    def _save(self, session: dict) -> None:
        if self.sessions_dir is not None:
            atomic_write_json(
                os.path.join(self.sessions_dir, f"{session['session_id']}.json"), session
            )

    def create(self, session_id: str) -> dict:
        now = time.time()
        session = {"session_id": session_id, "messages": [], "created_at": now, "last_active": now}
        self._sessions[session_id] = session
        self._save(session)
        return session

    def append(self, session_id: str, role: str, content: str) -> dict:
        session = self._sessions[session_id]
        session["messages"].append({"role": role, "content": content})
        session["last_active"] = time.time()
        self._save(session)
        return session

    def delete(self, session_id: str) -> bool:
        removed = self._sessions.pop(session_id, None) is not None
        if self.sessions_dir is not None:
            path = os.path.join(self.sessions_dir, f"{session_id}.json")
            if os.path.exists(path):
                os.unlink(path)
        return removed

    def get(self, session_id: str) -> dict | None:
        return self._sessions.get(session_id)

    def list_sessions(self) -> list[dict]:
        return list(self._sessions.values())
