"""Prometheus text exposition format (version 0.0.4), hand-rolled.

The repo is standard-library only, so no Prometheus client library is
used. This module renders the exact metric families the Grafana
dashboard and alert rules consume; metric names here are the contract
— renaming one breaks ``deploy/grafana/sentenial-x-dashboard.json``
and ``deploy/prometheus/alerts.yaml``.
"""

from __future__ import annotations

import math

from core.metrics.collector import DECISIONS, ENTROPY_BANDS, TRUST_BUCKETS


def _escape_label(value: str) -> str:
    return (
        value.replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n")
    )


def _escape_help(value: str) -> str:
    return value.replace("\\", "\\\\").replace("\n", "\\n")


def _labels(**pairs: str) -> str:
    if not pairs:
        return ""
    rendered = ",".join(f'{k}="{_escape_label(v)}"' for k, v in pairs.items())
    return "{" + rendered + "}"


def _format_number(value: float) -> str:
    if math.isinf(value):
        return "+Inf" if value > 0 else "-Inf"
    if math.isnan(value):
        return "Nan"
    if float(value).is_integer():
        return str(int(value))
    return repr(float(value))


class _Body:
    def __init__(self) -> None:
        self.lines: list[str] = []

    def family(self, name: str, kind: str, help_text: str) -> None:
        self.lines.append(f"# HELP {name} {_escape_help(help_text)}")
        self.lines.append(f"# TYPE {name} {kind}")

    def sample(self, name: str, value, labels: str = "") -> None:
        self.lines.append(f"{name}{labels} {_format_number(value)}")

    def text(self) -> str:
        return "\n".join(self.lines) + "\n"


def render_metrics(snapshot: dict) -> str:
    """Render a collector snapshot as Prometheus exposition text."""
    body = _Body()

    body.family(
        "sentinelx_requests_total",
        "counter",
        "Total gateway requests, one policy_decision event each.",
    )
    body.sample("sentinelx_requests_total", snapshot["requests_total"])

    body.family(
        "sentinelx_telemetry_events_total",
        "counter",
        "Telemetry events by event type.",
    )
    for event, count in sorted(snapshot["telemetry_events"].items()):
        body.sample(
            "sentinelx_telemetry_events_total", count, _labels(event=event)
        )

    body.family(
        "sentinelx_policy_decisions_total",
        "counter",
        "Policy decisions by decision.",
    )
    for decision in DECISIONS:
        body.sample(
            "sentinelx_policy_decisions_total",
            snapshot["policy_decisions"][decision],
            _labels(decision=decision),
        )

    body.family(
        "sentinelx_entropy_band_total",
        "counter",
        "Policy decisions by Alethia entropy band.",
    )
    for band in ENTROPY_BANDS:
        body.sample(
            "sentinelx_entropy_band_total",
            snapshot["entropy_bands"][band],
            _labels(band=band),
        )

    body.family(
        "sentinelx_trust_score",
        "histogram",
        "Distribution of Alethia trust scores from policy decisions.",
    )
    scores = snapshot["trust_scores"]
    for edge in TRUST_BUCKETS:
        count = sum(1 for score in scores if score <= edge)
        body.sample(
            "sentinelx_trust_score_bucket", count, _labels(le=_format_number(edge))
        )
    body.sample("sentinelx_trust_score_bucket", len(scores), _labels(le="+Inf"))
    body.sample("sentinelx_trust_score_count", len(scores))
    body.sample("sentinelx_trust_score_sum", snapshot["trust_sum"])

    body.family(
        "sentinelx_screened_reasons_total",
        "counter",
        "Heuristic screen reasons observed on screened requests.",
    )
    for reason, count in sorted(snapshot["screened_reasons"].items()):
        body.sample(
            "sentinelx_screened_reasons_total", count, _labels(reason=reason)
        )

    body.family(
        "sentinelx_events_total",
        "counter",
        "Task lifecycle events by event type.",
    )
    for event_type, count in sorted(snapshot["event_types"].items()):
        body.sample(
            "sentinelx_events_total", count, _labels(event_type=event_type)
        )

    body.family(
        "sentinelx_flagged_tasks_total",
        "counter",
        "Tasks held for review (flagged events).",
    )
    body.sample("sentinelx_flagged_tasks_total", snapshot["flagged_total"])

    body.family(
        "sentinelx_tasks_held_current",
        "gauge",
        "Tasks currently awaiting review.",
    )
    body.sample("sentinelx_tasks_held_current", snapshot["held_current"])

    body.family(
        "sentinelx_errors_total",
        "counter",
        "Failed requests by error code.",
    )
    for code, count in sorted(snapshot["errors"].items()):
        body.sample("sentinelx_errors_total", count, _labels(error_code=code))

    body.family(
        "sentinelx_request_duration_ms",
        "summary",
        "Gateway request durations in milliseconds (count and sum only).",
    )
    body.sample("sentinelx_request_duration_ms_count", snapshot["duration_count"])
    body.sample("sentinelx_request_duration_ms_sum", snapshot["duration_sum"])

    return body.text()
