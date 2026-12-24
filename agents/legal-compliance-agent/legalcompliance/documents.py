"""Document inventory with versioning. Rows sharing an id (or title if
no id) are versions of one document; the highest parseable version is
'latest', the rest superseded. Unparseable/missing versions are flagged,
never ordered by guesswork. Locations are recorded, not fetched."""
from __future__ import annotations

import re

from .ingest import Register, parse_date, rows, unavailable


def version_key(version) -> tuple | None:
    if version is None or version == "":
        return None
    parts = re.findall(r"\d+", str(version))
    return tuple(int(p) for p in parts) if parts else None


def document_inventory(reg: Register) -> dict:
    if reg.section("documents") is None:
        return {"available": False, **unavailable(
            "no 'documents' section in register")}
    groups: dict[str, list[dict]] = {}
    for d in rows(reg, "documents"):
        key = str(d.get("id") or d.get("title") or "(unnamed)")
        updated = parse_date(d.get("updated_date"))
        groups.setdefault(key, []).append({
            "id": d.get("id"), "title": d.get("title"),
            "version": d.get("version"),
            "version_key": version_key(d.get("version")),
            "location": d.get("location"), "owner": d.get("owner"),
            "updated_date": updated.isoformat() if updated else None,
            "missing_fields": [f for f, v in
                               (("title", d.get("title")),
                                ("version", d.get("version")),
                                ("location", d.get("location"))) if not v],
        })
    inventory, duplicates = [], []
    for key, versions in sorted(groups.items()):
        parseable = [v for v in versions if v["version_key"] is not None]
        latest = max(parseable, key=lambda v: v["version_key"]) if parseable else None
        seen: dict[tuple, int] = {}
        for v in parseable:
            seen[v["version_key"]] = seen.get(v["version_key"], 0) + 1
        dup = [".".join(map(str, k)) for k, n in seen.items() if n > 1]
        if dup:
            duplicates.append({"document": key, "duplicate_versions": dup})
        inventory.append({
            "document": key, "versions_recorded": len(versions),
            "latest_version": latest["version"] if latest else None,
            "latest_available": latest is not None,
            "latest_location": latest["location"] if latest else None,
            "superseded_count": len(versions) - (1 if latest else 0),
            "unversioned_rows": sum(1 for v in versions
                                    if v["version_key"] is None),
            "versions": [{k: v[k] for k in
                          ("version", "location", "owner", "updated_date",
                           "missing_fields")} for v in versions],
        })
    all_rows = [v for g in groups.values() for v in g]
    return {
        "available": True,
        "documents": len(inventory), "rows_total": len(all_rows),
        "superseded_total": sum(i["superseded_count"] for i in inventory),
        "missing_location_count": sum(1 for v in all_rows if not v["location"]),
        "missing_version_count": sum(1 for v in all_rows
                                     if v["version_key"] is None),
        "duplicate_versions": duplicates,
        "inventory": inventory,
        "note": "Inventory only: documents are not opened, read, or "
                "verified to exist at their recorded location.",
    }
