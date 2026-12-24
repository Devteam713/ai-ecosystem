"""Threat intel log over indicators from sources the operator supplies.

No feeds are fetched and no indicator is looked up anywhere; this logs,
labels confidence, and ages what Erik pastes in from his own sources.

Staleness vs `as_of` (by age = as_of - first_seen, or last_seen if given):
  fresh <= 7 days | aging 8-30 | stale > 30 | expired when expires_at
  is before as_of (expired wins over age bands).
Actionable = not expired, not stale, and confidence medium/high.
"""
from __future__ import annotations

from collections import Counter
from datetime import date

from .io_utils import InputError, load_records, norm, parse_date

CONFIDENCE = ("low", "medium", "high")
FRESH_DAYS, STALE_DAYS = 7, 30


def assess_indicator(row: dict, as_of=None) -> dict:
    as_of_date = parse_date(as_of, "as_of") if as_of else date.today()
    indicator = str(row.get("indicator") or "").strip()
    if not indicator:
        raise InputError("intel row missing required field: indicator")
    confidence = norm(row.get("confidence")) or "low"
    if confidence not in CONFIDENCE:
        raise InputError(
            f"indicator {indicator!r}: confidence must be low|medium|high, "
            f"got {row.get('confidence')!r}")
    seen_raw = row.get("last_seen") or row.get("first_seen") or row.get("seen")
    if not seen_raw:
        raise InputError(
            f"indicator {indicator!r}: needs first_seen or last_seen date")
    seen = parse_date(seen_raw, "first_seen/last_seen")
    age_days = (as_of_date - seen).days
    expires_raw = row.get("expires_at") or row.get("expiry")
    expires = parse_date(expires_raw, "expires_at") if expires_raw else None
    if expires and expires < as_of_date:
        status = "expired"
    elif age_days <= FRESH_DAYS:
        status = "fresh"
    elif age_days <= STALE_DAYS:
        status = "aging"
    else:
        status = "stale"
    return {
        "indicator": indicator,
        "type": norm(row.get("type")) or "unspecified",
        "source": str(row.get("source") or "unspecified"),
        "confidence": confidence,
        "first_seen": str(row.get("first_seen") or seen_raw),
        "last_seen": str(row.get("last_seen") or seen_raw),
        "expires_at": expires.isoformat() if expires else None,
        "age_days": age_days,
        "status": status,
        "actionable": status in ("fresh", "aging")
                      and confidence in ("medium", "high"),
        "note": str(row.get("note") or ""),
    }


def intel_summary(rows: list[dict], as_of=None) -> dict:
    if not rows:
        raise InputError("no intel indicators supplied")
    as_of_date = parse_date(as_of, "as_of") if as_of else date.today()
    assessed = [assess_indicator(r, as_of=as_of_date) for r in rows]
    return {
        "as_of": as_of_date.isoformat(),
        "indicator_count": len(assessed),
        "by_status": dict(Counter(a["status"] for a in assessed)),
        "by_confidence": dict(Counter(a["confidence"] for a in assessed)),
        "by_source": dict(Counter(a["source"] for a in assessed)),
        "by_type": dict(Counter(a["type"] for a in assessed)),
        "actionable_count": sum(1 for a in assessed if a["actionable"]),
        "actionable": [a for a in assessed if a["actionable"]],
        "stale_or_expired": [a for a in assessed
                             if a["status"] in ("stale", "expired")],
        "indicators": assessed,
        "method": "fresh <=7d, aging 8-30d, stale >30d, expired past "
                  "expires_at; actionable = fresh/aging + medium/high "
                  "confidence. Operator-supplied sources only; nothing "
                  "is fetched or looked up.",
    }


def summary_from_file(path, as_of=None) -> dict:
    records, synthetic = load_records(
        path, keys=("indicators", "intel", "records", "data", "rows"))
    result = intel_summary(records, as_of=as_of)
    result["synthetic"] = synthetic
    if synthetic:
        result["data_label"] = "SYNTHETIC SAMPLE DATA - not real intel"
    return result
