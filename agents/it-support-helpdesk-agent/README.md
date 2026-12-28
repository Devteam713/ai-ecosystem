# IT Support Helpdesk Agent

**Internal IT helpdesk triage: ticket priority/category queues, SLA breach and at-risk tracking, backlog aging, and knowledge-base draft candidates from recurring resolved categories over supplied ticket records.**

Distinct from customer-support-agent (external customer tickets/CSAT): this agent triages internal employee IT tickets and KB gaps. It resets no credentials, accesses no device/account, and sends no replies.

Coverage is reported first; every missing field is **unavailable**, never
invented. Python 3 standard library only; no database, no connectors, no
network.

## Hard boundary

Supplied ticket metadata only; never handles, requests, or resets credentials, never accesses a device or account, and never sends a reply. Requester identity is excluded/masked, never echoed. Approval-gated: recommends/drafts only; Erik approves
before any change, send, spend, or enforcement. Secret-shaped values
refused, never echoed; missing data is unavailable, never invented.

The gate to real numbers is explicit: **Erik supplies ticket metadata (JSON `{"tickets": [...]}`) exported from his own helpdesk, without requester identities or credentials.** The bundled
example data is labeled synthetic everywhere it appears and is not
Erik's data.

## Quick start

```bash
cd ~/workspace/it-support-helpdesk-agent
python3 -m it_support_helpdesk demo
python3 -m it_support_helpdesk analyze examples/synthetic.json --as-of 2026-12-27
python3 -m unittest discover -s tests -v
```

JSON on stdout. Exit codes: **0** ok (unavailable reported in-band),
**2** usage/input error with a clean `error: ...` on stderr. Secret-shaped
arguments are refused before parsing and never echoed.

## Decision rules

- **SLA state:** supplied `sla_hours` vs supplied `age_hours` (open) or `resolution_hours` (resolved): breached / at-risk (>=80% of SLA) / within / unavailable when either input is missing — never assumed within SLA.
- **Backlog:** open tickets by priority and category; oldest open age reported when supplied.
- **KB draft candidates:** categories with >=3 resolved tickets and no `kb_article` supplied are flagged as draft candidates (drafts only, approval-gated).
- **Account-access category** is flagged `route_to_identity_process` and never given a credential-handling step.
- **Priority:** priority weight (critical 40 … low 5) + breached 50 / at-risk 20 + age over 72h 10.
- Duplicate ids are skipped and counted; secret-shaped rows are refused
  by category only.

## Honest limits

- Triages supplied ticket metadata only; it cannot diagnose a device, verify resolution quality, or see ticket contents beyond supplied fields.
- SLA math uses supplied age/resolution hours; it does not compute business-hour calendars.
- No persistence, notifications, or ticketing: file in, JSON out.

## Learning

Wired to the Agent Learning Core pattern: see `LEARNING.md`.
`python3 learning.py "<task>" success|fail|partial [feedback -1..1]`
records outcomes (feedback-driven adaptation, not ML training).

MIT licensed. Original code, no vendor branding, no secrets.
