"""Local JSON store: import deals, add/update stage, log activities.
This is a single-file store the user owns — no hosted CRM, no sync,
no multi-user locking. Writes are atomic via temp-file replace."""
from __future__ import annotations

import json
import os
import tempfile
from datetime import date
from pathlib import Path

from .ingest import (STAGES, IngestError, load_dataset, normalize_stage,
                     parse_date, serialize_deal)


def load_store(path) -> dict:
    p = Path(path)
    if not p.exists():
        return {"deals": [], "activities": []}
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
    except json.JSONDecodeError as e:
        raise IngestError(f"store {path} is not valid JSON: {e}") from e
    if not isinstance(data, dict) or not isinstance(data.get("deals"), list):
        raise IngestError(f"store {path} must be an object with a deals list")
    data.setdefault("activities", [])
    return data


def save_store(path, store) -> None:
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=str(p.parent), suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            json.dump(store, fh, indent=2)
        os.replace(tmp, p)
    except BaseException:
        if os.path.exists(tmp):
            os.unlink(tmp)
        raise


def store_deals(store) -> list[dict]:
    """Store rows (JSON strings) back to typed deal dicts."""
    from .ingest import DATE_FIELDS, NUMBER_FIELDS
    deals = []
    for row in store["deals"]:
        d = dict(row)
        for f in DATE_FIELDS:
            if isinstance(d.get(f), str):
                d[f] = parse_date(d[f])
        for f in NUMBER_FIELDS:
            if d.get(f) is not None:
                d[f] = float(d[f])
        deals.append(d)
    return deals


def import_into_store(store_path, file_path, map_override=None) -> dict:
    ds = load_dataset(file_path, map_override=map_override)
    store = load_store(store_path)
    by_id = {str(d["id"]): d for d in store["deals"]}
    added = updated = 0
    for deal in ds.deals:
        row = serialize_deal(deal)
        if str(row["id"]) in by_id:
            updated += 1
        else:
            added += 1
        by_id[str(row["id"])] = row
    store["deals"] = list(by_id.values())
    save_store(store_path, store)
    return {"store": str(store_path), "imported_from": str(file_path),
            "synthetic_source": ds.synthetic, "added": added,
            "updated_existing_ids": updated,
            "total_deals_in_store": len(store["deals"]),
            "coverage": ds.coverage()}


def add_deal(store_path, fields: dict) -> dict:
    store = load_store(store_path)
    if not fields.get("id"):
        raise IngestError("add requires --id")
    if any(str(d["id"]) == str(fields["id"]) for d in store["deals"]):
        raise IngestError(f"deal id {fields['id']!r} already exists in store")
    stage = normalize_stage(fields.get("stage") or "new")
    if stage is None:
        raise IngestError(f"unknown stage {fields.get('stage')!r}; "
                          f"stages: {', '.join(STAGES)}")
    row = {k: v for k, v in fields.items() if v is not None}
    row["stage"] = stage
    row.setdefault("created_date", date.today().isoformat())
    store["deals"].append(row)
    save_store(store_path, store)
    return {"added": row, "total_deals_in_store": len(store["deals"])}


def set_stage(store_path, deal_id, stage_raw, on=None) -> dict:
    stage = normalize_stage(stage_raw)
    if stage is None:
        raise IngestError(f"unknown stage {stage_raw!r}; "
                          f"stages: {', '.join(STAGES)}")
    store = load_store(store_path)
    for row in store["deals"]:
        if str(row["id"]) == str(deal_id):
            old = row.get("stage")
            when = on or date.today().isoformat()
            row["stage"] = stage
            row["updated_date"] = when
            row["last_activity_date"] = when
            if stage in ("won", "lost") and not row.get("close_date"):
                row["close_date"] = when
            store["activities"].append(
                {"deal_id": str(deal_id), "date": when,
                 "type": "stage_change",
                 "note": f"{old} -> {stage}", "owner": row.get("owner")})
            save_store(store_path, store)
            return {"id": str(deal_id), "from": old, "to": stage,
                    "date": when, "activity_logged": True}
    raise IngestError(f"deal id {deal_id!r} not in store")


def log_activity(store_path, deal_id, type_, note=None, on=None,
                 owner=None, next_follow_up=None) -> dict:
    store = load_store(store_path)
    when = on or date.today().isoformat()
    if parse_date(when) is None:
        raise IngestError(f"unparseable date {when!r} (use YYYY-MM-DD)")
    found = None
    for row in store["deals"]:
        if str(row["id"]) == str(deal_id):
            found = row
            break
    if found is None:
        raise IngestError(f"deal id {deal_id!r} not in store; add/import "
                          "it before logging activity")
    entry = {"deal_id": str(deal_id), "date": when, "type": type_,
             "note": note, "owner": owner or found.get("owner")}
    store["activities"].append(entry)
    found["last_activity_date"] = when
    found["updated_date"] = when
    if next_follow_up:
        if parse_date(next_follow_up) is None:
            raise IngestError(f"unparseable follow-up date {next_follow_up!r}")
        found["next_follow_up_date"] = next_follow_up
    save_store(store_path, store)
    return {"logged": entry, "deal_last_activity_date": when,
            "next_follow_up_date": found.get("next_follow_up_date")}
