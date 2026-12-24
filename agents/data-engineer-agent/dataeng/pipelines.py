"""Pipeline register + ETL job definitions (names you supply; no
connection is opened and no job is executed)."""
from __future__ import annotations

from .registry import unavailable


def _field(rec: dict, name: str):
    v = rec.get(name)
    return v if v not in (None, "") else None


def pipeline_register(reg) -> dict:
    if not reg.pipelines:
        return unavailable("no 'pipelines' section records in register")
    jobs_by_pipeline: dict[str, list[str]] = {}
    for job in reg.jobs:
        if job.get("pipeline") and job.get("name"):
            jobs_by_pipeline.setdefault(job["pipeline"], []).append(
                job["name"])
    rows, incomplete = [], []
    for p in reg.pipelines:
        name = _field(p, "name")
        missing = [f for f in ("name", "owner", "source", "destination")
                   if not _field(p, f)]
        if missing:
            incomplete.append({"name": name, "missing_fields": missing})
        rows.append({
            "name": name,
            "owner": _field(p, "owner"),
            "source": _field(p, "source"),
            "destination": _field(p, "destination"),
            "schedule": _field(p, "schedule"),
            "description": _field(p, "description"),
            "jobs": sorted(jobs_by_pipeline.get(name, [])) if name else [],
        })
    known = {r["name"] for r in rows if r["name"]}
    orphan_jobs = sorted({j["name"] for j in reg.jobs
                          if j.get("name")
                          and j.get("pipeline") not in known})
    return {
        "available": True,
        "count": len(rows),
        "pipelines": rows,
        "incomplete_records": incomplete,
        "jobs_referencing_unknown_pipeline": orphan_jobs,
        "note": "source/destination are supplied names; nothing was "
                "connected to or verified live",
    }


def job_definitions(reg) -> dict:
    if not reg.jobs:
        return unavailable("no 'jobs' section records in register")
    catalog = {t["name"] for t in reg.transforms if t.get("name")}
    rows, incomplete, unknown_transforms = [], [], set()
    for j in reg.jobs:
        name = _field(j, "name")
        missing = [f for f in ("name", "pipeline", "source", "destination")
                   if not _field(j, f)]
        if missing:
            incomplete.append({"name": name, "missing_fields": missing})
        transforms = j.get("transforms") or []
        if not isinstance(transforms, list):
            transforms = [transforms]
        transforms = [str(t) for t in transforms]
        if catalog:
            unknown_transforms.update(t for t in transforms
                                      if t not in catalog)
        rows.append({
            "name": name,
            "pipeline": _field(j, "pipeline"),
            "source": _field(j, "source"),
            "destination": _field(j, "destination"),
            "schedule": _field(j, "schedule"),
            "transforms": transforms,
        })
    return {
        "available": True,
        "count": len(rows),
        "jobs": rows,
        "incomplete_records": incomplete,
        "transforms_not_in_catalog": sorted(unknown_transforms),
        "note": "definitions only - no job was run by this tool",
    }
