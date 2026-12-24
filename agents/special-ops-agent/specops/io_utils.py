"""Shared input parsing: CSV/JSON files the operator supplies. No network."""
from __future__ import annotations

import csv
import io
import json
from datetime import date, datetime, timezone
from pathlib import Path


class InputError(ValueError):
    """Clean, user-facing input error (CLI exit 2)."""


def read_text(path) -> str:
    p = Path(path)
    if not p.is_file():
        raise InputError(f"file not found: {path}")
    return p.read_text(encoding="utf-8-sig")


def is_synthetic(text: str, data=None) -> bool:
    if "SYNTHETIC" in text[:2000].upper():
        return True
    if isinstance(data, dict):
        return bool(data.get("synthetic")) or "SYNTHETIC" in str(
            data.get("data_label", "")).upper()
    return False


def load_records(path, keys=("records", "data", "rows", "items")):
    """Return (list[dict], synthetic_bool). Accepts CSV or JSON.

    JSON may be a list of objects or an object wrapping one under a known
    key. CSV comment lines starting with '#' are skipped (a '# SYNTHETIC'
    comment labels the dataset in every output).
    """
    text = read_text(path)
    suffix = Path(path).suffix.lower()
    if suffix == ".json" or text.lstrip()[:1] in "[{":
        try:
            data = json.loads(text)
        except json.JSONDecodeError as e:
            raise InputError(f"invalid JSON in {path}: {e}") from e
        synthetic = is_synthetic(text, data)
        if isinstance(data, dict):
            for key in keys:
                if isinstance(data.get(key), list):
                    return data[key], synthetic
            return [data], synthetic
        if isinstance(data, list):
            return data, synthetic
        raise InputError(f"{path}: expected a JSON list or object")
    lines = [ln for ln in text.splitlines() if not ln.lstrip().startswith("#")]
    if not lines:
        raise InputError(f"{path}: no data rows")
    reader = csv.DictReader(io.StringIO("\n".join(lines)))
    if not reader.fieldnames:
        raise InputError(f"{path}: missing CSV header row")
    rows = [{(k or "").strip(): (v.strip() if isinstance(v, str) else v)
             for k, v in row.items() if k} for row in reader]
    return rows, is_synthetic(text)


def load_json(path):
    text = read_text(path)
    try:
        data = json.loads(text)
    except json.JSONDecodeError as e:
        raise InputError(f"invalid JSON in {path}: {e}") from e
    return data, is_synthetic(text, data)


def parse_date(value, field="date") -> date:
    if isinstance(value, date) and not isinstance(value, datetime):
        return value
    if isinstance(value, datetime):
        return value.date()
    s = str(value).strip()
    try:
        return date.fromisoformat(s[:10])
    except ValueError:
        raise InputError(f"invalid {field}: {value!r} (want YYYY-MM-DD)")


def parse_ts(value, field="timestamp") -> datetime:
    """ISO-8601 timestamp; naive values are treated as UTC."""
    if isinstance(value, datetime):
        dt = value
    else:
        s = str(value).strip().replace("Z", "+00:00")
        try:
            dt = datetime.fromisoformat(s)
        except ValueError:
            raise InputError(
                f"invalid {field}: {value!r} (want ISO-8601, "
                "e.g. 2026-12-24T09:00:00Z)")
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt


def norm(value) -> str:
    return str(value or "").strip().lower().replace("-", "_").replace(" ", "_")


def split_list(value) -> list[str]:
    """Accept a list, or a ';'/',' separated string. Returns normalized items."""
    if value is None:
        return []
    if isinstance(value, (list, tuple)):
        return [norm(v) for v in value if str(v).strip()]
    return [norm(part) for part in str(value).replace(",", ";").split(";")
            if part.strip()]
