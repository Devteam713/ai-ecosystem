"""Load and validate an ML registry (JSON records you supply).

Registry shape (all sections optional; missing = unavailable, never
invented):

{
  "label": "SYNTHETIC SAMPLE DATA ..."        // optional, propagated
  "models":      [{"name", "version", "status":
                    "draft|staging|production|archived",
                   "metrics": {name: number}, "dataset_ref",
                   "framework", "created_at", "owner"}],
  "eval_runs":   [{"id", "model", "version", "dataset_ref",
                   "metrics": {name: number}, "at", "notes"}],
  "experiments": [{"id", "name", "hypothesis", "status",
                   "model_ref", "result", "at"}],
  "deployments": [{"model", "version", "environment",
                   "checklist": {item: true|false},
                   "approver", "approved_at"}],
  "drift":       [{"feature",
                   "reference": [numbers] | "reference_bins": [shares],
                   "current":   [numbers] | "current_bins":   [shares]}]
}

Records only: nothing here trains a model, runs an eval, or deploys
anything. Metrics and distributions are as supplied.
"""
from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

from .safety import scan_text, scan_value

SECTIONS = ("models", "eval_runs", "experiments", "deployments", "drift")


class RegistryError(ValueError):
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


def numeric_metrics(rec: dict) -> dict:
    """{metric: float} from a record's metrics dict; non-numeric dropped
    (and countable by the caller via the raw dict)."""
    raw = rec.get("metrics")
    if not isinstance(raw, dict):
        return {}
    return {str(k): float(v) for k, v in raw.items()
            if isinstance(v, (int, float)) and not isinstance(v, bool)}


class Registry:
    def __init__(self, data: dict, source: str = ""):
        if not isinstance(data, dict):
            raise RegistryError("registry must be a JSON object with "
                                "sections: " + ", ".join(SECTIONS))
        self.data = data
        self.source = source
        label = data.get("label")
        self.label = label if isinstance(label, str) else None
        self.synthetic = bool(
            data.get("_synthetic")
            or (self.label and "synthetic" in self.label.lower()))
        for section in SECTIONS:
            value = data.get(section, [])
            if value is None:
                value = []
            if not isinstance(value, list) or \
                    not all(isinstance(r, dict) for r in value):
                raise RegistryError(
                    f"section '{section}' must be a list of objects")
            setattr(self, section, value)

    def coverage(self) -> dict:
        present = [s for s in SECTIONS if getattr(self, s)]
        return {
            "source": self.source or None,
            "synthetic_sample": self.synthetic,
            "label": self.label,
            "sections_present": present,
            "sections_missing": [s for s in SECTIONS if s not in present],
            "counts": {s: len(getattr(self, s)) for s in SECTIONS},
            "note": "records only - no training, eval execution, or "
                    "deployment is performed or claimed",
        }


def load_registry(path) -> Registry:
    p = Path(path)
    try:
        text = p.read_text(encoding="utf-8")
    except OSError as e:
        raise RegistryError(f"cannot read {path}: {e.strerror or e}")
    scan_text(text)  # refuse secret-shaped input before parsing, un-echoed
    try:
        data = json.loads(text)
    except json.JSONDecodeError as e:
        raise RegistryError(f"{path} is not valid JSON: {e.msg} "
                            f"(line {e.lineno})")
    scan_value(data)
    return Registry(data, source=str(path))
