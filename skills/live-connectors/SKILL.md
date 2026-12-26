---
name: live-connectors
description: Wire agents to live data through Erik's connected services with fail-closed adapters and honest live/gated/supplied labels. Use when connecting an agent to Plaid, Gmail, Calendar, GitHub, Vercel, market data, KEV, or similar.
---

# Live Connectors

Layer: `~/workspace/agent-sandbox/supervision/live.py` — audit registry for all 132 agents + adapters; results publish to `fleet-live.json` (see dashboard-feed skill).

## Rules
- Read the connector doc before claiming a connection; verify status live.
- Fail-closed: connector down/unauthed/expired = `unavailable`, never invented data. Empty result proves nothing until the right account/source was queried (Gmail: always explicit `--account`).
- Label every agent `data_source: live|gated|supplied|unavailable` + `last_live_run`. "Every agent live" is a claim to prove per agent, not assume.
- Public feed: coverage/status/counts only — balances, subjects, titles, PII withheld. Generalize blockers publicly.
- No sends/posts/trades/money movement through adapters. Paper-only trading (public prices), read-only finance.
- Secrets never in feed, files, or chat; references only.

## Workflow
1. Audit agent's source: supplied-file vs connector-capable; map to connected services.
2. Adapter: pull real data, normalize to agent input, run agent, record output + timestamp.
3. Gated agents: name Erik's exact tap (sign-in, link account, key) — one line each.
4. Publish updated feed; report live/gated/supplied counts named.
