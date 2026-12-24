"""Append-only JSONL audit log. Never logs raw values or filter values."""
from __future__ import annotations

import fcntl
import json
import os
from datetime import datetime, timezone
from pathlib import Path


def audit_path_for(catalog_path: str) -> str:
    return str(catalog_path) + ".audit.jsonl"


def log_event(audit_path: str, actor: str, action: str,
              dataset: str | None = None, detail: dict | None = None) -> dict:
    event = {
        "at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "actor": actor or os.environ.get("USER", "local"),
        "action": action,
        "dataset": dataset,
        "detail": detail or {},
    }
    p = Path(audit_path)
    p.parent.mkdir(parents=True, exist_ok=True)
    with open(p, "a", encoding="utf-8") as f:
        fcntl.flock(f, fcntl.LOCK_EX)
        f.write(json.dumps(event) + "\n")
        f.flush()
        os.fsync(f.fileno())
        fcntl.flock(f, fcntl.LOCK_UN)
    return event


def read_events(audit_path: str, limit: int = 50) -> list[dict]:
    p = Path(audit_path)
    if not p.is_file():
        return []
    events = []
    for line in p.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            events.append(json.loads(line))
        except json.JSONDecodeError:
            continue  # corrupt line skipped, never fatal
    return events[-limit:] if limit and limit > 0 else events
