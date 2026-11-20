"""Metrics collector: aggregate the SX-01 stores into metric values.

Reads ``telemetry.jsonl``, ``events.jsonl``, and ``tasks.json`` fresh
on every call (no caching), so a scrape always reflects the current
store state. Every value comes from a real store row; an empty store
yields zeros, never demo numbers.

Sources and their metric mapping:

- ``policy_decision`` telemetry events (one per gateway request):
  request counts, policy decision counts, entropy band counts, and
  the trust-score distribution.
- ``screened`` telemetry events: screened-reason counts.
- ``completed`` / ``failed`` telemetry events: error counts by code
  and request-duration count/sum.
- ``flagged`` task events: flagged-task counts.
- ``tasks.json`` records with status ``awaiting_review``: the current
  held-task gauge.

Window aggregates (last ``WINDOW_SECONDS`` by event timestamp) feed
the alert evaluator in :mod:`core.metrics.alerts`. Rows without a
usable timestamp still count toward totals but never toward a window.
"""

from __future__ import annotations

import time
from collections import Counter

from core.store.store import EventLog, TaskStore, TelemetryLog

WINDOW_SECONDS = 300
DECISIONS = ("allow", "flag_for_review", "block")
ENTROPY_BANDS = ("empty", "short", "low", "high", "normal")
TRUST_BUCKETS = (0.0, 0.25, 0.5, 0.75, 1.0)


def _is_number(value) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def _in_window(event: dict, now: float) -> bool:
    timestamp = event.get("timestamp")
    if not _is_number(timestamp):
        return False
    return 0 <= now - float(timestamp) <= WINDOW_SECONDS


def collect_metrics(data_dir: str | None = None) -> dict:
    """Aggregate the stores under ``data_dir`` into a metric snapshot."""
    telemetry = TelemetryLog(data_dir).all()
    events = EventLog(data_dir).all()
    tasks = TaskStore(data_dir).all()
    now = time.time()

    telemetry_by_event: Counter = Counter()
    decisions: Counter = Counter()
    bands: Counter = Counter()
    trust_scores: list[float] = []
    screened_reasons: Counter = Counter()
    errors: Counter = Counter()
    event_types: Counter = Counter()
    duration_count = 0
    duration_sum = 0.0
    flagged_total = 0

    window_decisions: list[dict] = []
    window_failed = 0
    window_finished = 0

    for event in telemetry:
        kind = event.get("event")
        if not isinstance(kind, str):
            continue
        telemetry_by_event[kind] += 1
        if kind == "policy_decision":
            decision = event.get("decision")
            if decision in DECISIONS:
                decisions[decision] += 1
            band = event.get("entropy_band")
            if band in ENTROPY_BANDS:
                bands[band] += 1
            trust = event.get("trust_score")
            if _is_number(trust):
                trust_scores.append(float(trust))
            if _in_window(event, now):
                window_decisions.append(
                    {
                        "decision": decision,
                        "entropy_band": band,
                        "trust_score": float(trust) if _is_number(trust) else None,
                    }
                )
        elif kind == "screened":
            for reason in event.get("reasons") or []:
                if isinstance(reason, str):
                    screened_reasons[reason] += 1
        elif kind in ("completed", "failed"):
            duration = event.get("duration_ms")
            if _is_number(duration):
                duration_count += 1
                duration_sum += float(duration)
            if kind == "failed":
                code = event.get("error_code")
                if isinstance(code, str) and code:
                    errors[code] += 1
            if _in_window(event, now):
                window_finished += 1
                if kind == "failed":
                    window_failed += 1

    for event in events:
        event_type = event.get("event_type")
        if isinstance(event_type, str):
            event_types[event_type] += 1
            if event_type == "flagged":
                flagged_total += 1

    held_current = sum(1 for task in tasks if task.get("status") == "awaiting_review")

    return {
        "requests_total": sum(decisions.values()),
        "telemetry_events": dict(telemetry_by_event),
        "policy_decisions": {d: decisions[d] for d in DECISIONS},
        "entropy_bands": {b: bands[b] for b in ENTROPY_BANDS},
        "trust_scores": trust_scores,
        "trust_sum": sum(trust_scores),
        "screened_reasons": dict(screened_reasons),
        "event_types": dict(event_types),
        "flagged_total": flagged_total,
        "held_current": held_current,
        "errors": dict(errors),
        "duration_count": duration_count,
        "duration_sum": duration_sum,
        "window": {
            "decisions": window_decisions,
            "failed": window_failed,
            "finished": window_finished,
        },
    }
