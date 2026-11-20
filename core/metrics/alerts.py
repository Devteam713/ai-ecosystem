"""Alert evaluation against live store values (SX-03).

The alert rules shipped for Prometheus live in
``deploy/prometheus/alerts.yaml`` as PromQL. This module evaluates the
SAME thresholds over the collector's recent-window aggregates, so the
rule logic can be proven against real metric values without a live
Prometheus server — which this environment cannot run (containers do
not start here).

Correspondence between each PromQL rule and its evaluator below:

- ``SentinelXHighBlockRate`` — PromQL block share over 5m > 0.2;
  evaluator: block decisions / window decisions.
- ``SentinelXEntropyAnomaly`` — PromQL high-band share over 5m > 0.3;
  evaluator: high-band decisions / window decisions.
- ``SentinelXLowTrustSurge`` — PromQL trust-bucket le=0.5 share > 0.4;
  evaluator: window decisions with trust_score < 0.5 / window decisions.
  (Bucket le=0.5 counts scores <= 0.5; the evaluator uses < 0.5, a
  deliberately stricter cut, so evaluator firing implies the PromQL
  share is at least as high.)
- ``SentinelXHighErrorRate`` — PromQL failed share over 5m > 0.1;
  evaluator: window failed / window finished.

Each rule also requires a minimum sample (5 observations in the
window), mirroring the ``>= 5`` guard in the PromQL expressions, so a
single bad request never fires an alert on its own. The ``for: 5m``
hold period in the YAML is a Prometheus-side behavior and is NOT
evaluated here; the evaluator proves the threshold expression fires,
not the hold. Evaluation against a real Prometheus/Grafana stack is
still pending real infrastructure.
"""

from __future__ import annotations

from core.metrics.collector import WINDOW_SECONDS

MIN_SAMPLE = 5
LOW_TRUST_CUT = 0.5

ALERT_RULES = (
    {
        "alert": "SentinelXHighBlockRate",
        "expr": (
            'sum(increase(sentinelx_policy_decisions_total{decision="block"}[5m]))'
            " / sum(increase(sentinelx_policy_decisions_total[5m])) > 0.2"
            " and sum(increase(sentinelx_policy_decisions_total[5m])) >= 5"
        ),
        "threshold": 0.2,
        "severity": "warning",
        "summary": "Blocked-request share over 5m above 20%",
    },
    {
        "alert": "SentinelXEntropyAnomaly",
        "expr": (
            'sum(increase(sentinelx_entropy_band_total{band="high"}[5m]))'
            " / sum(increase(sentinelx_entropy_band_total[5m])) > 0.3"
            " and sum(increase(sentinelx_entropy_band_total[5m])) >= 5"
        ),
        "threshold": 0.3,
        "severity": "warning",
        "summary": "High-entropy-band share over 5m above 30%",
    },
    {
        "alert": "SentinelXLowTrustSurge",
        "expr": (
            'sum(increase(sentinelx_trust_score_bucket{le="0.5"}[5m]))'
            " / sum(increase(sentinelx_trust_score_count[5m])) > 0.4"
            " and sum(increase(sentinelx_trust_score_count[5m])) >= 5"
        ),
        "threshold": 0.4,
        "severity": "warning",
        "summary": "Low-trust decision share over 5m above 40%",
    },
    {
        "alert": "SentinelXHighErrorRate",
        "expr": (
            "sum(increase(sentinelx_errors_total[5m]))"
            " / sum(increase(sentinelx_requests_total[5m])) > 0.1"
            " and sum(increase(sentinelx_requests_total[5m])) >= 5"
        ),
        "threshold": 0.1,
        "severity": "warning",
        "summary": "Failed-request share over 5m above 10%",
    },
)


def _rate(numerator: int, denominator: int):
    if denominator == 0:
        return None
    return numerator / denominator


def evaluate_alerts(snapshot: dict) -> list[dict]:
    """Evaluate every rule over the snapshot's recent window.

    Returns one result per rule: alert name, firing boolean, observed
    value (None when the window lacks the minimum sample), threshold,
    and sample size. Never fires on an insufficient sample.
    """
    window = snapshot["window"]
    decisions = window["decisions"]
    sample = len(decisions)
    block_count = sum(1 for d in decisions if d["decision"] == "block")
    high_count = sum(1 for d in decisions if d["entropy_band"] == "high")
    low_trust_count = sum(
        1
        for d in decisions
        if d["trust_score"] is not None and d["trust_score"] < LOW_TRUST_CUT
    )
    finished = window["finished"]
    failed = window["failed"]

    values = {
        "SentinelXHighBlockRate": (
            _rate(block_count, sample) if sample >= MIN_SAMPLE else None
        ),
        "SentinelXEntropyAnomaly": (
            _rate(high_count, sample) if sample >= MIN_SAMPLE else None
        ),
        "SentinelXLowTrustSurge": (
            _rate(low_trust_count, sample) if sample >= MIN_SAMPLE else None
        ),
        "SentinelXHighErrorRate": (
            _rate(failed, finished) if finished >= MIN_SAMPLE else None
        ),
    }
    samples = {
        "SentinelXHighBlockRate": sample,
        "SentinelXEntropyAnomaly": sample,
        "SentinelXLowTrustSurge": sample,
        "SentinelXHighErrorRate": finished,
    }
    results = []
    for rule in ALERT_RULES:
        value = values[rule["alert"]]
        results.append(
            {
                "alert": rule["alert"],
                "firing": value is not None and value > rule["threshold"],
                "value": value,
                "threshold": rule["threshold"],
                "sample": samples[rule["alert"]],
                "window_seconds": WINDOW_SECONDS,
                "summary": rule["summary"],
            }
        )
    return results
