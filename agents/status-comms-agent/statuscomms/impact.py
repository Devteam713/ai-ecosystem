"""Customer impact summary from supplied data only. Counts/durations are
computed solely from supplied numbers/timestamps; anything not supplied
is unavailable, never estimated."""
from __future__ import annotations
from .ingest import get, as_list, parse_datetime, text

SERVICE_STATES = ("operational", "degraded", "partial_outage", "outage", "maintenance")
ALIASES = {"up": "operational", "ok": "operational", "down": "outage",
           "partial": "partial_outage", "slow": "degraded"}
SEVERITY_RANK = {s: i for i, s in enumerate(
    ("operational", "maintenance", "degraded", "partial_outage", "outage"))}

def _state(v):
    s = str(v).strip().lower().replace(" ", "_").replace("-", "_") if v else ""
    if s in SERVICE_STATES:
        return s, None
    if s in ALIASES:
        return ALIASES[s], None
    return None, (f"unknown service state {v!r}" if s else "service state unavailable")

def impact_summary(data):
    warnings = []
    services = []
    for s in as_list(get(data, "services", "affected_services", "components")):
        if not isinstance(s, dict):
            s = {"name": s}
        name = text(get(s, "name", "service"))
        state, warn = _state(get(s, "status", "state"))
        if warn:
            warnings.append(f"{name or 'unnamed service'}: {warn}")
        services.append({
            "name": name or "unavailable",
            "state": state or "unavailable",
            "impact": text(get(s, "impact", "description")) or "unavailable",
        })
    if not services:
        warnings.append("no services supplied; impact unavailable")
    known = [s["state"] for s in services if s["state"] != "unavailable"]
    worst = max(known, key=lambda s: SEVERITY_RANK[s]) if known else None
    affected = get(data, "affected_customers", "customers_affected", "affected_users")
    if isinstance(affected, bool) or not isinstance(affected, (int, float)):
        affected_val = "unavailable"
        if affected is not None:
            warnings.append("affected_customers supplied but not a number; unavailable")
    else:
        affected_val = affected
    regions = [text(r) for r in as_list(get(data, "regions", "affected_regions"))]
    regions = [r for r in regions if r]
    features = [text(f) for f in as_list(get(data, "affected_features", "features"))]
    features = [f for f in features if f]
    started = parse_datetime(get(data, "started_at", "start", "detected_at"))
    resolved = parse_datetime(get(data, "resolved_at", "end", "mitigated_at"))
    duration = None
    if started and resolved and resolved >= started:
        duration = round((resolved - started).total_seconds() / 60, 1)
    counts = {st: sum(1 for s in services if s["state"] == st) for st in SERVICE_STATES}
    return {
        "basis": "supplied data only; missing figures unavailable, never estimated",
        "title": text(get(data, "title", "incident")) or "unavailable",
        "services": services,
        "counts_by_state": counts,
        "worst_supplied_state": worst or "unavailable",
        "worst_state_label": "worst of supplied service states (heuristic ordering)",
        "affected_customers": affected_val,
        "regions": regions if regions else "unavailable",
        "affected_features": features if features else "unavailable",
        "impact_text": text(get(data, "impact", "customer_impact")) or "unavailable",
        "started_at": started.isoformat() if started else "unavailable",
        "resolved_at": resolved.isoformat() if resolved else "unavailable",
        "duration_minutes": duration if duration is not None else "unavailable",
        "warnings": warnings,
    }
