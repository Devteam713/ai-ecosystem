"""Outage declaration + SEV1-SEV4 severity from supplied impact fields only.
Availability focus (service down/degraded), not cyber incident response."""
from __future__ import annotations
from datetime import timedelta
from .ingest import coverage, get, parse_bool, parse_datetime, parse_number, unavailable

CRITERIA = [
    {"severity": "SEV1", "criteria": "data_loss=true, OR users_affected_pct>=75, OR "
     "(critical_function_down=true AND users_affected_pct>=50)",
     "update_cadence_minutes": 30},
    {"severity": "SEV2", "criteria": "users_affected_pct>=25, OR "
     "(critical_function_down=true AND users_affected_pct>=10), OR "
     "revenue_impact_usd_per_hour>=10000",
     "update_cadence_minutes": 60},
    {"severity": "SEV3", "criteria": "users_affected_pct>=5, OR "
     "critical_function_down=true, OR revenue_impact_usd_per_hour>=1000",
     "update_cadence_minutes": 240},
    {"severity": "SEV4", "criteria": "impact supplied but below SEV3 thresholds "
     "(minor/degraded, workaround typically available)",
     "update_cadence_minutes": 1440},
]

def _impact(data):
    imp = data.get("impact") if isinstance(data.get("impact"), dict) else data
    return {
        "users_affected_pct": parse_number(get(imp, "users_affected_pct",
                                               "pct_users_affected")),
        "critical_function_down": parse_bool(get(imp, "critical_function_down")),
        "data_loss": parse_bool(get(imp, "data_loss")),
        "workaround_available": parse_bool(get(imp, "workaround_available")),
        "revenue_impact_usd_per_hour": parse_number(
            get(imp, "revenue_impact_usd_per_hour", "revenue_per_hour_usd")),
    }

def classify(impact):
    """Return (severity, matched_reasons) or (None, []) if no impact supplied."""
    pct, crit = impact["users_affected_pct"], impact["critical_function_down"]
    loss, rev = impact["data_loss"], impact["revenue_impact_usd_per_hour"]
    if pct is None and crit is None and loss is None and rev is None:
        return None, []
    if pct is not None and not 0 <= pct <= 100:
        raise ValueError("users_affected_pct must be between 0 and 100")
    reasons = []
    if loss is True:
        reasons.append("data_loss=true")
    if pct is not None and pct >= 75:
        reasons.append(f"users_affected_pct {pct:g} >= 75")
    if crit is True and pct is not None and pct >= 50:
        reasons.append("critical function down with >=50% users affected")
    if reasons:
        return "SEV1", reasons
    if pct is not None and pct >= 25:
        reasons.append(f"users_affected_pct {pct:g} >= 25")
    if crit is True and pct is not None and pct >= 10:
        reasons.append("critical function down with >=10% users affected")
    if rev is not None and rev >= 10000:
        reasons.append(f"revenue impact ${rev:g}/hour >= $10000/hour")
    if reasons:
        return "SEV2", reasons
    if pct is not None and pct >= 5:
        reasons.append(f"users_affected_pct {pct:g} >= 5")
    if crit is True:
        reasons.append("critical function down")
    if rev is not None and rev >= 1000:
        reasons.append(f"revenue impact ${rev:g}/hour >= $1000/hour")
    if reasons:
        return "SEV3", reasons
    return "SEV4", ["supplied impact below SEV3 thresholds"]

def declare_incident(ds):
    data = ds["data"]
    impact = _impact(data)
    severity, reasons = classify(impact)
    declared_at = parse_datetime(get(data, "declared_at", "detected_at"))
    cadence = next((c["update_cadence_minutes"] for c in CRITERIA
                    if c["severity"] == severity), None)
    if severity is None:
        declaration = {"status": "not_declared",
                       "reason": "no impact fields supplied; severity unavailable, "
                                 "not guessed"}
    else:
        declaration = {"status": "declared", "severity": severity,
                       "matched_criteria": reasons}
    if declared_at is not None and cadence is not None:
        next_update = (declared_at + timedelta(minutes=cadence)).isoformat()
    else:
        next_update = unavailable("declared_at/detected_at timestamp or severity "
                                  "not supplied")
    return {
        "coverage": coverage(ds),
        "basis": "severity from supplied impact fields only; thresholds are a "
                 "labeled local policy heuristic, not an industry standard",
        "incident_id": get(data, "incident_id", "id") or unavailable(
            "incident_id not supplied; none invented"),
        "title": get(data, "title", "summary") or unavailable("title not supplied"),
        "service": get(data, "service") or unavailable("service not supplied"),
        "impact_supplied": {k: (v if v is not None else unavailable("not supplied"))
                            for k, v in impact.items()},
        "declaration": declaration,
        "severity": severity,
        "update_cadence_minutes": cadence if cadence is not None else unavailable(
            "severity unavailable"),
        "next_update_due": next_update,
        "severity_criteria": CRITERIA,
        "scope_note": "availability incident command; not cyber IR/forensics. "
                      "No paging, sending, restart, rollback, or infra change "
                      "is performed by this agent.",
    }
