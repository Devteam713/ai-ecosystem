"""Transform catalog: supplied transform definitions, cross-checked
against the transforms jobs claim to use."""
from __future__ import annotations

from .registry import unavailable


def transform_catalog(reg) -> dict:
    if not reg.transforms:
        return unavailable("no 'transforms' section records in register")
    used_by: dict[str, list[str]] = {}
    for job in reg.jobs:
        for t in job.get("transforms") or []:
            if job.get("name"):
                used_by.setdefault(str(t), []).append(job["name"])
    rows, incomplete = [], []
    by_kind: dict[str, int] = {}
    for t in reg.transforms:
        name = t.get("name")
        missing = [f for f in ("name", "kind", "description")
                   if not t.get(f)]
        if missing:
            incomplete.append({"name": name, "missing_fields": missing})
        kind = str(t.get("kind") or "(unspecified)")
        by_kind[kind] = by_kind.get(kind, 0) + 1
        rows.append({
            "name": name,
            "kind": t.get("kind"),
            "description": t.get("description"),
            "inputs": t.get("inputs"),
            "outputs": t.get("outputs"),
            "owner": t.get("owner"),
            "used_by_jobs": sorted(used_by.get(name, [])) if name else [],
        })
    catalog_names = {r["name"] for r in rows if r["name"]}
    return {
        "available": True,
        "count": len(rows),
        "by_kind": dict(sorted(by_kind.items())),
        "transforms": rows,
        "incomplete_records": incomplete,
        "unused_in_catalog": sorted(
            n for n in catalog_names if not used_by.get(n)),
        "used_but_not_in_catalog": sorted(
            n for n in used_by if n not in catalog_names),
        "note": "catalog of supplied definitions; transform code is "
                "not stored, run, or verified here",
    }
