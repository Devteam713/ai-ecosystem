# Deploy

This repo is local-development only. There is no production deployment
target, no CI deploy step, and no publishing step.

- Run tests: `python3 -m unittest discover -s tests -t .` (from the repo root).
- Run the demo CLI: `python3 -m apps.cli.main demo` (requires a real
  backend; with none reachable it fails cleanly with
  `adapter_not_configured` and instructions).
- Optional local backend: `docker compose up -d ollama` (see `compose.yaml`).
  The gateway can then use the `local-ollama-*` deployments once their
  `model` fields are set to models the Ollama server actually serves;
  live behavior against it is untested from the build environment.

Do not point the shipped configs at a production backend, and do
not commit a real `.env` file (`.env` is git-ignored).

## SX-03 — Prometheus + Grafana monitoring

The dashboard server (`python3 -m apps.dashboard.server --port 8000`)
exposes `GET /metrics` on the same host: the live SX-01 stores
rendered as Prometheus text exposition format (see
`docs/monitoring-sx03.md` for the metric catalog). The server binds
`127.0.0.1` by design, so a Prometheus server must run on the **same
host** to scrape it; do not expose the dashboard port to reach a
remote Prometheus — change the bind deliberately if that is ever
wanted, and add authentication first.

Prometheus scrape config (example):

```yaml
global:
  scrape_interval: 15s
scrape_configs:
  - job_name: sentinelx
    static_configs:
      - targets: ['127.0.0.1:8000']
rule_files:
  - deploy/prometheus/alerts.yaml
```

The alert rules live in `deploy/prometheus/alerts.yaml`. Their
threshold logic is proven against live store values by the evaluator
in `core/metrics/alerts.py` (see the SX-03 proof run) and against
recorded series by `promtool test rules
deploy/prometheus/alerts_test.yaml`; the `for: 5m` hold period is
enforced by Prometheus itself.

Grafana: import `deploy/grafana/sentenial-x-dashboard.json`
(Dashboards → Import), pointed at the Prometheus data source that
scrapes the job above. Every panel uses the exact metric names the
`/metrics` endpoint emits.

Honest boundary: a real Prometheus 3.16.0 has now scraped this
endpoint live (2026-11-10, both jobs `up`, both rule groups loaded;
see `docs/monitoring-sx03.md`), and Grafana 13.3.1 imported the
dashboard via the API and returned real values through its query
API in the same run. The stack ran from `~/sx03-stack/` and was
stopped after the proof. What is proven: the endpoint serves real
values that move with real pipeline events, the dashboard
references exactly those metric names, and the alert threshold
logic fires against live values in a controlled breach
(evaluator) and against recorded series (`promtool test rules`).
Nothing here simulates a Prometheus or Grafana server.

## SX-07 — Docker and deployment hardening

Deployment artifacts now exist, but no live deployment target yet:

- `Dockerfile` (python:3.12-slim, non-root user, no secrets baked in,
  `HEALTHCHECK` on `/health`) and `.dockerignore` (excludes `.env`,
  `data/`, caches, tests). The image's exact file set was proven to
  run the dashboard standalone from a clean copy.
- `compose.app.yaml`: app service with a localhost-only port publish
  (`127.0.0.1:8000:8000` — the dashboard has no authentication),
  bare-name environment passthrough (no secret values in the file),
  a named volume for `/data`, and a `/health` healthcheck. Pair it
  with `compose.yaml` only if a local Ollama backend is wanted.
- Health endpoints on the dashboard server: `GET /health` (liveness)
  and `GET /ready` (readiness — strictly parses all four stores,
  answers 503 on corruption without echoing content). The server
  binds `127.0.0.1` by default; `--host 0.0.0.0` exists only for
  running inside a container.
- Secrets gate: `python3 tools/secrets_scan.py .` (0 findings across
  the tree). Provider keys come from environment variables only.
- Rollback: `deploy/rollback.md` (procedure) and `deploy/rollback.sh`
  (executable script: verifies the backup, saves the current target
  aside, restores the backup, preserves `data/`, re-verifies). The
  dry-run is recorded in the rollback doc.

Honest boundary: no container image has been built or run in this
environment (the container runtime cannot start here), so the
Dockerfile and compose file are statically validated only. A real
`docker build` / `docker run` / `docker compose up`, and a production
rollback, are still pending real infrastructure.
