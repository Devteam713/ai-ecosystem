"""Health and readiness checks for the dashboard server (SX-07).

Liveness (``GET /health``) only proves the server process answers. Readiness
(``GET /ready``) additionally proves every shared store parses strictly:

- ``tasks.json`` and ``workflows.json`` must be JSON objects.
- ``events.jsonl`` and ``telemetry.jsonl`` must parse line by line; a single
  corrupt line makes the store not-ready.

A missing store file is an empty store, not an error: a fresh data
directory is ready. This strictness is deliberate and differs from the
store readers in :mod:`core.store.store`, which skip corrupt JSONL lines
when rendering; readiness is the gate that catches that corruption
instead of letting the dashboard serve partial rows.

Results never echo file contents: errors name the store file and the
error type only, so a corrupt record's content can never leak through
a health endpoint.
"""

from __future__ import annotations

import json
import os

STORE_FILES = ("tasks.json", "workflows.json", "events.jsonl", "telemetry.jsonl")


def check_store_file(data_dir: str, name: str) -> dict:
    """Strictly parse one store file. Missing file means an empty store."""
    path = os.path.join(data_dir, name)
    if not os.path.exists(path):
        return {"status": "ok", "records": 0}
    try:
        with open(path, encoding="utf-8") as handle:
            if name.endswith(".json"):
                data = json.load(handle)
                if not isinstance(data, dict):
                    return {"status": "error", "error": "invalid_shape"}
                return {"status": "ok", "records": len(data)}
            count = 0
            for line in handle:
                line = line.strip()
                if not line:
                    continue
                json.loads(line)  # Raises on a corrupt line: fail, don't skip.
                count += 1
            return {"status": "ok", "records": count}
    except (ValueError, OSError) as exc:
        return {"status": "error", "error": type(exc).__name__}


def check_readiness(data_dir: str) -> dict:
    """Readiness for a data directory: every store must parse strictly."""
    stores = {name: check_store_file(data_dir, name) for name in STORE_FILES}
    errors = [name for name, result in stores.items() if result["status"] == "error"]
    return {
        "status": "not_ready" if errors else "ready",
        "stores": stores,
        "errors": errors,
    }
