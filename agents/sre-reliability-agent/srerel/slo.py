"""SLO / error-budget math from supplied metrics only. No telemetry is
collected; observed numbers are exactly what the user supplied."""
from __future__ import annotations
from .ingest import coverage, get, parse_number, unavailable

def _service(s):
    name = get(s, "name", "service") or unavailable("name not supplied")
    target = parse_number(get(s, "target_pct", "slo_target_pct", "target"))
    window_days = parse_number(get(s, "window_days"))
    total = parse_number(get(s, "total_events"))
    good = parse_number(get(s, "good_events"))
    observed_pct = parse_number(get(s, "observed_pct", "observed_availability_pct"))
    elapsed = parse_number(get(s, "elapsed_fraction_of_window", "elapsed_fraction"))
    base = {"name": name, "target_pct": target if target is not None
            else unavailable("target_pct not supplied"),
            "window_days": window_days if window_days is not None
            else unavailable("window_days not supplied")}
    if target is None or not 0 < target < 100:
        return {**base, "status": "unavailable",
                "reason": "target_pct missing or not between 0 and 100 (exclusive)"}
    if total is not None and good is not None:
        if total <= 0 or good < 0 or good > total:
            return {**base, "status": "unavailable",
                    "reason": "total_events/good_events supplied but invalid "
                              "(need 0 <= good <= total, total > 0)"}
        observed_pct = good / total * 100
    if observed_pct is None or not 0 <= observed_pct <= 100:
        return {**base, "status": "unavailable",
                "reason": "observed data not supplied (need total_events+"
                          "good_events or observed_pct); not estimated"}
    allowed_err = 100 - target            # percent
    observed_err = 100 - observed_pct     # percent
    burn = observed_err / allowed_err if allowed_err else None
    out = {**base,
           "observed_pct": round(observed_pct, 4),
           "observed_error_pct": round(observed_err, 4),
           "allowed_error_pct": round(allowed_err, 4),
           "burn_rate": round(burn, 3),
           "burn_rate_basis": "observed error rate / allowed error rate; "
                              ">1 burns budget faster than the window allows"}
    if window_days is not None and window_days > 0:
        out["allowed_downtime_minutes_in_window"] = round(
            window_days * 1440 * allowed_err / 100, 1)
    else:
        out["allowed_downtime_minutes_in_window"] = unavailable(
            "window_days not supplied")
    if total is not None and good is not None:
        allowed_bad = total * allowed_err / 100
        consumed_bad = total - good
        remaining_bad = allowed_bad - consumed_bad
        out.update({
            "total_events": total, "good_events": good,
            "bad_events_consumed": consumed_bad,
            "bad_events_allowed": round(allowed_bad, 1),
            "error_budget_remaining_events": round(remaining_bad, 1),
            "error_budget_remaining_pct": round(remaining_bad / allowed_bad * 100, 1)
            if allowed_bad else unavailable("zero allowed bad events"),
            "budget_basis": "event counts supplied; remaining = allowed - consumed",
        })
        remaining_pct = out["error_budget_remaining_pct"]
    elif elapsed is not None and 0 < elapsed <= 1:
        consumed_frac = burn * elapsed
        remaining_pct = round((1 - consumed_frac) * 100, 1)
        out.update({
            "elapsed_fraction_of_window": elapsed,
            "error_budget_remaining_pct": remaining_pct,
            "error_budget_remaining_events": unavailable(
                "event counts not supplied; only percent-of-budget computed"),
            "budget_basis": "observed_pct + elapsed fraction supplied; consumed "
                            "fraction = burn_rate x elapsed fraction",
        })
    else:
        remaining_pct = None
        out.update({
            "error_budget_remaining_pct": unavailable(
                "need event counts, or observed_pct + elapsed_fraction_of_window"),
            "error_budget_remaining_events": unavailable("event counts not supplied"),
            "budget_basis": "burn rate only; budget remaining unavailable",
        })
    if remaining_pct is not None and remaining_pct <= 0:
        out["status"] = "error_budget_exhausted"
    elif burn > 1:
        out["status"] = "burning_faster_than_budget"
    elif remaining_pct is not None and remaining_pct < 25:
        out["status"] = "within_budget_low_remaining"
    else:
        out["status"] = "within_budget"
    out["recommendation_note"] = ("Status is arithmetic on supplied numbers. Any "
        "release freeze, rollback, restart, or infra change is a human decision "
        "requiring explicit authorization; this agent performs none.")
    return out

def slo_report(ds):
    data = ds["data"]
    services_in = data.get("services") if isinstance(data.get("services"), list) else []
    services = [_service(s) for s in services_in if isinstance(s, dict)]
    return {
        "coverage": coverage(ds),
        "basis": "supplied metrics only; no telemetry collected or invented",
        "services": services,
        "summary": {
            "services_reported": len(services),
            "exhausted": [s["name"] for s in services
                          if s.get("status") == "error_budget_exhausted"],
            "burning_faster_than_budget": [
                s["name"] for s in services
                if s.get("status") == "burning_faster_than_budget"],
            "unavailable": [s["name"] for s in services
                            if s.get("status") == "unavailable"],
        },
    }
