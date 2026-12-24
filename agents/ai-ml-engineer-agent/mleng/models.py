"""Model registry: versions, metrics, dataset refs, status."""
from __future__ import annotations

from .registry import numeric_metrics, parse_ts, unavailable

STATUSES = ("draft", "staging", "production", "archived")


def model_registry(reg, name: str | None = None) -> dict:
    if not reg.models:
        return unavailable("no 'models' section records in registry")
    recs = reg.models
    if name:
        recs = [m for m in recs if m.get("name") == name]
        if not recs:
            return unavailable(f"no model records named '{name}'")
    rows, incomplete = [], []
    by_status: dict[str, int] = {}
    for m in recs:
        metrics = numeric_metrics(m)
        missing = [f for f in ("name", "version", "status", "dataset_ref")
                   if not m.get(f)]
        if not metrics:
            missing.append("metrics")
        if missing:
            incomplete.append({"name": m.get("name"),
                               "version": m.get("version"),
                               "missing_fields": missing})
        status = str(m.get("status") or "(unspecified)")
        by_status[status] = by_status.get(status, 0) + 1
        rows.append({
            "name": m.get("name"),
            "version": m.get("version"),
            "status": m.get("status"),
            "status_recognized": status in STATUSES,
            "metrics": metrics,
            "dataset_ref": m.get("dataset_ref"),
            "framework": m.get("framework"),
            "created_at": m.get("created_at"),
            "owner": m.get("owner"),
        })
    latest: dict[str, dict] = {}
    for row in rows:
        if not row["name"]:
            continue
        cur = latest.get(row["name"])
        key = (parse_ts(row["created_at"]) is not None,
               parse_ts(row["created_at"]))
        if cur is None or key > cur[0]:
            latest[row["name"]] = (key, row)
    production = [f"{r['name']}@{r['version']}" for r in rows
                  if r["status"] == "production"]
    return {
        "available": True,
        "name_filter": name,
        "count": len(rows),
        "distinct_models": sorted({r["name"] for r in rows if r["name"]}),
        "by_status": dict(sorted(by_status.items())),
        "production_versions": production,
        "latest_by_created_at": {
            n: {"version": r["version"], "status": r["status"],
                "created_at": r["created_at"]}
            for n, (_, r) in sorted(latest.items())},
        "models": rows,
        "incomplete_records": incomplete,
        "note": "metrics/dataset refs as supplied; no model was trained, "
                "loaded, or evaluated by this tool",
    }
