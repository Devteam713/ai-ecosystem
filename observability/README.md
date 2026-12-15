# AI Ecosystem Observability

Self-hosted, Datadog-class observability for Erik's AI agents — no per-span
billing, data stays in his Vercel Blob store. **Scope: AI agents/platform
only** (Sentenial-X, RatTrap, X-Vector Pro, Revenue Rescue, MendMyData,
trading desks, Porkelon/GoGettaz bots). Pi apps are separate — Pi is for Pi —
and are deliberately not registered here.

## What it does
- **Ingest API** `POST /api/ingest` — LLM spans (model, tokens, latency,
  estimated cost, tool calls, trace/parent-agent for agent-to-agent traces),
  metrics, logs, events (`security_finding`, `deploy`, `ci`, `trade`).
  Per-agent API keys (SHA-256 hashes in `OBS_KEY_HASHES` env; plaintext shown
  once at generation), 120 req/min/key, 64KB / 100-record batch caps, schema
  validation, 7-day timestamp window.
- **Dashboard** `/` — agent registry with **live HTTP health checks** against
  real deployment URLs (registry-allowlisted only, SSRF-safe), span explorer
  with agent/model/status filters, token/cost/latency/error aggregates.
- **CI visibility** — GitHub Actions runs for registered repos; private repos
  show honest `pending_token` until `GITHUB_TOKEN` env is set.
- **Alerts** — evaluated on ingest over the trailing 24h: error rate >20%
  (≥10 spans), p95 latency >5s, cost >$5/window, high/critical security
  findings. Stored and shown in the alert feed, deduped by message.
- **Security feed** — Sentenial-X-shaped findings are first-class events.

## Instrument an agent in 5 minutes
1. Get the agent's key (generated once; hashes live in Vercel env
   `OBS_KEY_HASHES`, plaintext in the one-time keys file handed to Erik).
2. Copy `sdk/client.js` or `sdk/client.py` (zero deps).
3. `obs({url, key}).span({name, model, inputTokens, outputTokens, latencyMs})`
   after each LLM call; `.event({kind:'security_finding',...})` for findings.

## Storage & honest limits vs Datadog
- Vercel Blob JSONL, one file per UTC day, read-modify-write append:
  last-writer-wins under concurrent ingest, fine at current volume; move to
  Postgres/KV when span volume grows. Retention = whatever Blob holds;
  overview reads ≤7 days.
- Rate limiting is per serverless instance, not global.
- Cost is an estimate from a static price table; unknown models report
  `costUsd: null`, never a fabricated number.
- No APM auto-instrumentation, no log tailing, no infra metrics — agents
  push records explicitly via the SDK.

## AI Gateway
LLM route is Vercel AI Gateway, default model
`deepseek/deepseek-v4.1-flash-1214` (verified in `vercel ai-gateway models
list`), override with `AI_GATEWAY_MODEL`. Auth: `AI_GATEWAY_API_KEY` env or
project `VERCEL_OIDC_TOKEN`. Feature: `GET /api/summarize` — AI incident
summary over trailing-24h ingested data; honest `setup_pending` with no key,
`gateway_error` surfaced verbatim, never a substituted model.

## Erik gates
- `GITHUB_TOKEN` env (fine-grained, Actions:read) for private-repo CI.
- Rotate/regenerate agent keys: replace hashes in `OBS_KEY_HASHES`, redeploy.
- Keys file is plaintext-once: store it in a password manager, then delete.

## Dev
`npm test` (node --test, core logic). Deploy: `vercel --prod` from this dir;
requires `BLOB_READ_WRITE_TOKEN` (Blob store linked) + `OBS_KEY_HASHES`.
