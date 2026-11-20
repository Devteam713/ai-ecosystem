"""Prometheus metrics for Sentenial-X (SX-03), standard library only.

No third-party Prometheus client: the collector aggregates the SX-01
stores and the exposition module renders the Prometheus text format
by hand. Everything here is metadata-only — counts, bands, and codes
from the stores, never request or response content.
"""

from core.metrics.alerts import ALERT_RULES, evaluate_alerts
from core.metrics.collector import (
    DECISIONS,
    ENTROPY_BANDS,
    TRUST_BUCKETS,
    WINDOW_SECONDS,
    collect_metrics,
)
from core.metrics.exposition import render_metrics

__all__ = [
    "ALERT_RULES",
    "DECISIONS",
    "ENTROPY_BANDS",
    "TRUST_BUCKETS",
    "WINDOW_SECONDS",
    "collect_metrics",
    "evaluate_alerts",
    "render_metrics",
]
