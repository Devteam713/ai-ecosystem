"""Brand register: guidelines + asset inventory over a JSON file Erik supplies.

Register shape:
  {"brand": str,
   "guidelines": [{"id","category","rule","detail"?,"updated"?}],
   "assets": [{"name","type","path","version","owner"?,"notes"?}],
   "tokens": {"colors": {name: "#rrggbb"}, "fonts": {name: "Family"},
              "typography": {name: "value"}},
   "reviews": [{"date","reviewer"?,"answers": {item_id: "pass|fail|na"}}]}
Missing fields are reported unavailable, never invented.
"""
from __future__ import annotations
import json
from collections import Counter
from pathlib import Path

ASSET_TYPES = ("logo", "icon", "photo", "illustration", "font", "template",
               "document", "video", "other")


def load_register(path) -> dict:
    data = json.loads(Path(path).read_text())
    if not isinstance(data, dict):
        raise ValueError("register must be a JSON object")
    for key in ("guidelines", "assets", "reviews"):
        if key in data and not isinstance(data[key], list):
            raise ValueError(f"'{key}' must be a list")
    if "tokens" in data and not isinstance(data["tokens"], dict):
        raise ValueError("'tokens' must be an object")
    return data


def save_register(path, data: dict) -> None:
    Path(path).write_text(json.dumps(data, indent=2) + "\n")


def _label(data: dict) -> dict:
    return {"data_label": data["_label"]} if data.get("_label") else {}


def guidelines_summary(data: dict) -> dict:
    rows = data.get("guidelines")
    if rows is None:
        return {"available": False, "reason": "no 'guidelines' list in register",
                **_label(data)}
    by_cat = Counter((g.get("category") or "uncategorized") for g in rows)
    incomplete = [g.get("id") or g.get("rule") or "<unnamed>" for g in rows
                  if not g.get("rule") or not g.get("category")]
    return {"available": True, "brand": data.get("brand"),
            "guideline_count": len(rows),
            "by_category": dict(sorted(by_cat.items())),
            "incomplete_entries": incomplete,
            "guidelines": rows, **_label(data)}


def add_guideline(data: dict, category: str, rule: str, detail: str = "",
                  updated: str = "") -> dict:
    if not category.strip() or not rule.strip():
        raise ValueError("category and rule are required")
    rows = data.setdefault("guidelines", [])
    entry = {"id": f"g{len(rows) + 1:03d}", "category": category.strip(),
             "rule": rule.strip()}
    if detail:
        entry["detail"] = detail
    if updated:
        entry["updated"] = updated
    rows.append(entry)
    return entry


def add_asset(data: dict, name: str, asset_type: str, path: str,
              version: str, owner: str = "", notes: str = "") -> dict:
    for field, value in (("name", name), ("type", asset_type),
                         ("path", path), ("version", version)):
        if not str(value).strip():
            raise ValueError(f"asset {field} is required")
    if asset_type not in ASSET_TYPES:
        raise ValueError(f"asset type must be one of {', '.join(ASSET_TYPES)}")
    rows = data.setdefault("assets", [])
    if any(a.get("name") == name and a.get("version") == version for a in rows):
        raise ValueError(f"asset {name!r} version {version!r} already registered")
    entry = {"name": name, "type": asset_type, "path": path, "version": version}
    if owner:
        entry["owner"] = owner
    if notes:
        entry["notes"] = notes
    rows.append(entry)
    return entry


def asset_inventory(data: dict, check_paths: bool = False) -> dict:
    rows = data.get("assets")
    if rows is None:
        return {"available": False, "reason": "no 'assets' list in register",
                **_label(data)}
    by_type = Counter((a.get("type") or "unspecified") for a in rows)
    missing = {f: [a.get("name") or "<unnamed>" for a in rows if not a.get(f)]
               for f in ("name", "type", "path", "version")}
    out = {"available": True, "brand": data.get("brand"),
           "asset_count": len(rows),
           "by_type": dict(sorted(by_type.items())),
           "missing_fields": {k: v for k, v in missing.items() if v},
           "assets": rows, **_label(data)}
    if check_paths:
        # Only meaningful for local relative/absolute paths; URLs are skipped,
        # not guessed at.
        out["path_check"] = {
            a.get("name") or "<unnamed>": (
                "skipped_url" if str(a.get("path", "")).startswith(("http://", "https://"))
                else ("exists" if Path(str(a.get("path", ""))).exists() else "not_found"))
            for a in rows}
    return out
