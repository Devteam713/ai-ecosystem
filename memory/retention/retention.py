"""Retention expiry for memory stores.

Sessions expire after ``session_ttl_seconds`` of inactivity;
projects expire after ``project_ttl_seconds`` from creation.
``purge_expired`` removes expired entries and reports counts. It never
touches gateway telemetry or request content.
"""

from __future__ import annotations

import time
from dataclasses import dataclass


@dataclass
class RetentionPolicy:
    session_ttl_seconds: int = 30 * 24 * 3600
    project_ttl_seconds: int = 365 * 24 * 3600


def purge_expired(session_store, project_store, policy: RetentionPolicy, now: float | None = None) -> dict:
    now = time.time() if now is None else now
    removed_sessions = [
        s["session_id"]
        for s in session_store.list_sessions()
        if now - s["last_active"] > policy.session_ttl_seconds
    ]
    for session_id in removed_sessions:
        if hasattr(session_store, "delete"):
            session_store.delete(session_id)
        else:
            session_store._sessions.pop(session_id, None)
    removed_projects = [
        p["project_id"]
        for p in project_store.list_projects()
        if now - p["created_at"] > policy.project_ttl_seconds
    ]
    for project_id in removed_projects:
        if hasattr(project_store, "delete"):
            project_store.delete(project_id)
        else:
            project_store._projects.pop(project_id, None)
    return {
        "sessions_removed": len(removed_sessions),
        "projects_removed": len(removed_projects),
    }
