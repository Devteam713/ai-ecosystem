# SX-03 — Prometheus and Grafana monitoring

**Status:** Implemented (this repo, unpushed). **Stack:** Python 3.12, stdlib only.

## What this is

A hand-rolled Prometheus exporter over the SX-01 stores — no Prometheus
client library, because the repo takes no third-party dependencies.
The dashboard server exposes `GET /metrics` (same host, same
`127.0.0.1` bind as the dashboard), a Grafana dashboard definition
references exactly the metric names the endpoint emits, and
Prometheus alert rules ship with a stdlib evaluator that proves the
threshold logic against live store values.

## Endpoint

Run the dashboard, then scrape or curl:

```
python3 -m apps.dashboard.server --port 8000
curl http://127.0.0.1:8000/metrics
```

Response: Prometheus text exposition format, `Content-Type:
text/plain; version=0.0.4`. The collector re-reads
`telemetry.jsonl`, `events.jsonl`, and `tasks.json` on every scrape —
no caching, so values always reflect the current store state. An
empty store renders zeros, never demo numbers.

## Metric catalog

All metrics are metadata-only: counts, bands, and codes from the
stores. No request or response content ever reaches a metric.

| Metric | Type | Labels | Source |
|---|---|---|---|
| `sentinelx_requests_total` | counter | — | `policy_decision` events (one per request) |
| `sentinelx_telemetry_events_total` | counter | `event` | telemetry rows by event type |
| `sentinelx_policy_decisions_total` | counter | `decision` (`allow`, `flag_for_review`, `block`) | `policy_decision` events |
| `sentinelx_entropy_band_total` | counter | `band` (`empty`, `short`, `low`, `high`, `normal`) | `policy_decision` events |
| `sentinelx_trust_score` | histogram | `le` (0, 0.25, 0.5, 0.75, 1, +Inf) + `_count`, `_sum` | trust scores from `policy_decision` events |
| `sentinelx_screened_reasons_total` | counter | `reason` | `screened` events |
| `sentinelx_events_total` | counter | `event_type` | task lifecycle events |
| `sentinelx_flagged_tasks_total` | counter | — | `flagged` events |
| `sentinelx_tasks_held_current` | gauge | — | `tasks.json` rows with status `awaiting_review` |
| `sentinelx_errors_total` | counter | `error_code` | `failed` telemetry events |
| `sentinelx_request_duration_ms` | summary | `_count`, `_sum` only (no quantiles) | `completed`/`failed` durations |

Decision and band label sets are always emitted (zeros included) so
PromQL ratios do not go missing on a fresh install. Open-ended label
sets (reasons, error codes) emit only observed values.

## Alert rules

Shipped in `deploy/prometheus/alerts.yaml` (load via `rule_files`).
Each rule requires a minimum sample of 5 observations in the window,
so a single bad request never fires an alert on its own. The `for:
5m` hold period is enforced by Prometheus itself.

| Alert | Condition (PromQL, 5m window) | Threshold |
|---|---|---|
| `SentinelXHighBlockRate` | block share of decisions | > 0.2 |
| `SentinelXEntropyAnomaly` | high-band share of decisions | > 0.3 |
| `SentinelXLowTrustSurge` | trust-bucket `le=0.5` share | > 0.4 |
| `SentinelXHighErrorRate` | failed share of requests | > 0.1 |

The evaluator in `core/metrics/alerts.py` implements the same
thresholds over the collector's recent-window aggregates (last 300s
by event timestamp). One documented difference: the PromQL low-trust
rule counts bucket `le=0.5` (scores <= 0.5) while the evaluator counts
scores < 0.5 — deliberately stricter, so evaluator firing implies the
PromQL share is at least as high. A unit test pins the shipped YAML
expressions to the evaluator's expressions, so they cannot drift
silently.

## Grafana dashboard

`deploy/grafana/sentenial-x-dashboard.json` — import into Grafana
against the Prometheus data source scraping `/metrics`. Panels:
request rate, decisions by decision, entropy bands, trust-score
distribution, flagged total, tasks held now, error rate, mean request
duration, screened reasons. See `deploy/README.md` for the scrape
config.

## Proof run (real pipeline, real values)

Driver: `~/workspace/sx03-proof-run/sx03_proof.py` (log:
`sx03_proof.log`). Fresh store, live dashboard server, real TaskAPI
→ GatewayService → local Ollama-protocol test backend.

Before (empty store):

```
sentinelx_requests_total 0
sentinelx_policy_decisions_total{decision="allow"} 0
sentinelx_policy_decisions_total{decision="flag_for_review"} 0
sentinelx_policy_decisions_total{decision="block"} 0
sentinelx_entropy_band_total{band="high"} 0
sentinelx_trust_score_count 0
sentinelx_flagged_tasks_total 0
sentinelx_tasks_held_current 0
```

Five real requests (benign prose → allow; injection phrasing →
flag_for_review, released by a reviewer; secret-exfiltration phrasing
→ block pre-routing, `alethia_blocked`; encoded blob → high band,
flag_for_review; backend 503 injected → `max_attempts_exceeded`).
After:

```
sentinelx_requests_total 5
sentinelx_policy_decisions_total{decision="allow"} 2
sentinelx_policy_decisions_total{decision="flag_for_review"} 2
sentinelx_policy_decisions_total{decision="block"} 1
sentinelx_entropy_band_total{band="high"} 1
sentinelx_entropy_band_total{band="normal"} 4
sentinelx_trust_score_count 5
sentinelx_flagged_tasks_total 2
sentinelx_tasks_held_current 1
sentinelx_errors_total{error_code="alethia_blocked"} 1
sentinelx_errors_total{error_code="max_attempts_exceeded"} 1
```

Note: a blocked request has no result record (the gateway raises
before routing), so its decision is visible in telemetry and in
these metrics, not in a task result — that is the block working as
designed. The canary string embedded in proof inputs is absent from
the `/metrics` body.

Controlled breach (6 more blocked + 5 more high-band requests, all
through the same real pipeline), then alert evaluation against live
values:

```
sentinelx_requests_total 16
sentinelx_policy_decisions_total{decision="block"} 7
sentinelx_entropy_band_total{band="high"} 6
sentinelx_errors_total{error_code="alethia_blocked"} 7
SentinelXHighBlockRate: firing=True value=0.438 threshold=0.2 sample=16
SentinelXEntropyAnomaly: firing=True value=0.375 threshold=0.3 sample=16
SentinelXLowTrustSurge: firing=True value=0.875 threshold=0.4 sample=16
SentinelXHighErrorRate: firing=True value=0.500 threshold=0.1 sample=16
ALL FOUR ALERTS FIRING: True
```

## Live-stack evaluation (2026-11-10)

The "no live stack" boundary above is now closed for Prometheus.
Real Prometheus 3.16.0 (official binary, run locally on this host)
scraped the dashboard's `/metrics` every 15s alongside the omni
agent's `/metrics` (see the omni repo's
`docs/monitoring-sx03-omni.md` for that side's proof): both jobs
`up` on the targets API with no scrape errors, both rule groups
loaded (4 rules each), and the ai-ecosystem series present with
honest empty-store values (`sentinelx_requests_total 0`,
`sentinelx_policy_decisions_total{decision=...}` 0/0/0,
`sentinelx_tasks_held_current 0`).

The four 5m rules were additionally proven to fire by `promtool
test rules deploy/prometheus/alerts_test.yaml` (recorded
cumulative-counter series; firing after the `for: 5m` hold, silent
on healthy series). The omni side's 1m rules were proven firing
live in the same Prometheus run (anchor mismatch and ledger
tamper). A live 5m firing of these four rules in Prometheus —
sustaining a breach for 5+ minutes against real traffic — has not
been run; the Oct 26 evaluator proof plus the promtool proof is
the evidence for the threshold logic.

## Honest limits

- **Grafana rendering:** rendered live 2026-11-10 — Grafana
  13.3.1 imported the dashboard via the API
  (`/d/sentinelx-overview/sentenial-x-overview`, 9 panels) and
  the query API returned real values through the full chain
  (see the omni repo's `docs/monitoring-sx03-omni.md`). The
  stack ran from `~/sx03-stack/` and was stopped after the proof.
- The `for: 5m` hold period is now proven for the omni rules live
  and for these rules by `promtool test rules`; a live 5m firing
  of these four rules against real traffic has not been run.
- Trust histogram buckets and band edges inherit SX-02's heuristic
  limits: bands and scores are shape statistics, not a detector.
- The dashboard server binds `127.0.0.1` with no authentication, so
  Prometheus must run on the same host. Do not expose the port
  without adding authentication first.
