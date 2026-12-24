"""Load and validate a pipeline register (JSON definitions + logs).

Register shape (all sections optional; missing = unavailable, never
invented):

{
  "label": "SYNTHETIC SAMPLE DATA ..."        // optional, propagated
  "as_of": "2026-12-24T09:00:00Z",            // optional freshness clock
  "pipelines":       [{"name", "owner", "source", "destination",
                       "schedule", "description"}],
  "jobs":            [{"name", "pipeline", "source", "destination",
                       "transforms": [names], "schedule"}],
  "runs":            [{"job", "status": "success"|"fail",
                       "started_at", "duration_s", "rows_in",
                       "rows_out", "error"}],
  "schema_changes":  [{"table", "change_type", "column", "detail",
                       "at", "by", "breaking": true|false}],
  "freshness":       [{"dataset", "last_updated", "sla_hours"}],
  "transforms":      [{"name", "kind", "description", "inputs",
                       "outputs", "owner"}]
}

Definitions and logs only: nothing here opens a database connection,
runs a job, or claims to. Sources/destinations are names you supply.
"""
from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

from .safety import SecretRefused, scan_text, scan_value

SECTIONS = ("pipelines", "jobs", "runs", "schema_changes",
            "freshness", "transforms")


class RegisterError(ValueError):
    """Bad input file/shape (CLI exit 2)."""


def parse_ts(value):
    """Parse an ISO-8601 timestamp to aware UTC datetime, or None."""
    if not isinstance(value, str) or not value.strip():
        return None
    text = value.strip().replace("Z", "+00:00")
    try:
        dt = datetime.fromisoformat(text)
    except ValueError:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def unavailable(reason: str) -> dict:
    return {"available": False, "value": None, "reason": reason}


class Register:
    def __init__(self, data: dict, source: str = ""):
        if not isinstance(data, dict):
            raise RegisterError("register must be a JSON object with "
                                "sections: " + ", ".join(SECTIONS))
        self.data = data
        self.source = source
        label = data.get("label")
        self.label = label if isinstance(label, str) else None
        self.synthetic = bool(
            data.get("_synthetic")
            or (self.label and "synthetic" in self.label.lower()))
        self.as_of = parse_ts(data.get("as_of"))
        for section in SECTIONS:
            value = data.get(section, [])
            if value is None:
                value = []
            if not isinstance(value, list) or \
                    not all(isinstance(r, dict) for r in value):
                raise RegisterError(
                    f"section '{section}' must be a list of objects")
            setattr(self, section, value)

    def coverage(self) -> dict:
        present = [s for s in SECTIONS if getattr(self, s)]
        return {
            "source": self.source or None,
            "synthetic_sample": self.synthetic,
            "label": self.label,
            "as_of": self.as_of.isoformat() if self.as_of else None,
            "sections_present": present,
            "sections_missing": [s for s in SECTIONS if s not in present],
            "counts": {s: len(getattr(self, s)) for s in SECTIONS},
            "note": "definitions and logs only - no live database "
                    "connection is made or claimed",
        }


def load_register(path) -> Register:
    p = Path(path)
    try:
        text = p.read_text(encoding="utf-8")
    except OSError as e:
        raise RegisterError(f"cannot read {path}: {e.strerror or e}")
    scan_text(text)  # refuse secret-shaped input before parsing, un-echoed
    try:
        data = json.loads(text)
    except json.JSONDecodeError as e:
        raise RegisterError(f"{path} is not valid JSON: {e.msg} "
                            f"(line {e.lineno})")
    scan_value(data)
    return Register(data, source=str(path))
