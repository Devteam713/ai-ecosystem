"""JSON store: load, validate, save. Missing sections are reported as
unavailable downstream, never filled with invented content."""
from __future__ import annotations

import json
from pathlib import Path


class StoreError(ValueError):
    pass


SECTIONS = ("okrs", "decisions", "initiatives", "scenarios")
SWOT_KEYS = ("strengths", "weaknesses", "opportunities", "threats")


def empty_store() -> dict:
    return {"meta": {"synthetic": False, "label": None, "company": None,
                     "as_of": None},
            "okrs": [], "swot": {k: [] for k in SWOT_KEYS},
            "decisions": [], "initiatives": [], "scenarios": []}


def validate(store) -> dict:
    if not isinstance(store, dict):
        raise StoreError("store must be a JSON object")
    meta = store.get("meta", {})
    if not isinstance(meta, dict):
        raise StoreError("meta must be an object")
    for section in SECTIONS:
        value = store.get(section, [])
        if not isinstance(value, list) or not all(
                isinstance(x, dict) for x in value):
            raise StoreError(f"{section} must be a list of objects")
    swot = store.get("swot", {})
    if not isinstance(swot, dict):
        raise StoreError("swot must be an object")
    for key in SWOT_KEYS:
        value = swot.get(key, [])
        if not isinstance(value, list):
            raise StoreError(f"swot.{key} must be a list")
    return store


def load_store(path) -> dict:
    p = Path(path)
    if not p.exists():
        raise StoreError(f"store file not found: {path}")
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
    except json.JSONDecodeError as e:
        raise StoreError(f"invalid JSON in {path}: {e}") from e
    return validate(data)


def save_store(path, store: dict) -> None:
    validate(store)
    Path(path).write_text(json.dumps(store, indent=2) + "\n",
                          encoding="utf-8")


def coverage(store: dict) -> dict:
    """What was actually supplied. Empty section = unavailable, not zero
    performance."""
    swot = store.get("swot") or {}
    counts = {s: len(store.get(s) or []) for s in SECTIONS}
    counts["swot_items"] = sum(len(swot.get(k) or []) for k in SWOT_KEYS)
    meta = store.get("meta") or {}
    return {
        "counts": counts,
        "unavailable_sections": [s for s in SECTIONS if counts[s] == 0]
        + (["swot"] if counts["swot_items"] == 0 else []),
        "synthetic": bool(meta.get("synthetic")),
        "data_label": meta.get("label") or (
            "SYNTHETIC SAMPLE DATA" if meta.get("synthetic")
            else "user-supplied store"),
        "company": meta.get("company"),
        "as_of": meta.get("as_of"),
    }
