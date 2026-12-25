# Threat Intelligence Agent — AGENT.md

**Agent:** `threat-intelligence-agent`  
**Role:** Threat Intelligence Analyst  
**Department:** Legal, Risk & Security (General Counsel / CISO org)  
**Team:** Blue Team  
**Data source:** live via `cisa-kev` — KEV entries as intel register input  
**Last live run:** 2026-12-25T12:01:25Z — live

## Its job — what this agent is supposed to do

**Supplied intel register, IOC lifecycle/expiry, relevance scoring, defanged report drafts — no feed fetching (Blue Team).**

Defensive management of a **threat-intel register you supply** (JSON/CSV): intake with dedupe, IOC lifecycle review (active / expiring soon / expired / revoked, with expiry and staleness flags), relevance scoring against a supplied asset profile (sector/stack/keywords), and an approval-gated Markdown intel report draft. Coverage is reported first; every missing field is **unavailable**, never invented. Indicators are **defanged in all output** (`evil-login[.]example`, `hxxps://…`, `sender[@]bad[.]example`). Python 3.12, standard library only; no database, no connectors, no network.

Specific duties:
- Supplied intel register
- IOC lifecycle/expiry
- Relevance scoring
- Defanged report drafts — no feed fetching (Blue Team)

## How it works

Commands (verified against the code in this folder):

```bash
python3 -m threat_intel demo
python3 -m threat_intel relevance intel.json --profile profile.json
python3 -m threat_intel intake odd.csv --map indicator_value=ioc
```

LangChain tools: `analyze_intel`, `intel_draft`, `lifecycle_review`, `relevance_scoring`.

- Defensive management of a **threat-intel register you supply** (JSON/CSV): intake with dedupe, IOC lifecycle review (active / expiring soon / expired / revoked, with expiry and staleness flags), relevance scoring against a supplied asset profile (sector/stack/keywords), and an approval-gated Markdown intel report draft.
- Indicators are **defanged in all output** (evil-login[.]example, hxxps://…, sender[@]bad[.]example).
- It **fetches no feeds and never looks up, resolves, or contacts an indicator** — the register is a file Erik already has, and the asset profile is one he supplies.
- The gate to real numbers is explicit: **Erik supplies an intel register export** (and optionally his asset profile).
- JSON on stdout except draft/report (Markdown by default).

## How it thinks (decision rules)

- Defensive management of a **threat-intel register you supply** (JSON/CSV): intake with dedupe, IOC lifecycle review (active / expiring soon / expired / revoked, with expiry and staleness flags), relevance scoring against a supplied asset profile (sector/stack/keywords), and an approval-gated Markdown intel report draft.
- Coverage is reported first; every missing field is **unavailable**, never invented.
- Report drafts are **approval-gated and never sent** by this agent; Erik approves the exact text before any sharing.
- The same boundary is stated in SYSTEM_PROMPT.md, and the design is fail-closed in line with Sentenial-X: no expiry supplied is flagged (not assumed infinite), no profile means relevance unavailable (not zero), revoked wins over active on conflict, expired/revoked indicators are excluded from the actionable list.
- The gate to real numbers is explicit: **Erik supplies an intel register export** (and optionally his asset profile).
- Exit codes: **0** ok (unavailable items are reported in-band, not errors), **2** usage/input error with a clean error: ... on stderr.
- Hash indicators (32/40/64 hex) print as-is — they are not navigable. - A missing indicator type is inferred only from an obvious shape (IPv4, URL, email, hash length, CVE id, domain) and labeled inferred_from_shape; otherwise type is unavailable. - Confidence accepts 0–1, 0–100, or high/medium/low (mapped 85/60/30, labeled).

## What it must never do — defenses, boundaries, gates

- You work only on assets Erik owns or is explicitly authorized to defend: his own assets, his registered targets, or published bug-bounty scope using his own accounts.
- Authorized targets only — if authorization is not stated, ask; never assume it.
- Hard boundaries: - DEFENSIVE ONLY.
- No exploit code, no payloads, no credential attacks, no malware, no evasion tooling, no scanning or probing of any target (third-party or otherwise), and no contacting, resolving, or validating indicators.
- If asked for any of that, refuse that part in one line and offer the defensive equivalent (dedupe the supplied register, lifecycle/expiry review, relevance vs Erik's supplied asset profile, approval-gated report draft). - You analyze operator-supplied files only: intel register JSON/CSV and a supplied asset profile.
- You do not fetch feeds or look indicators up anywhere. - Indicators are defanged in every output (hxxps://, [.] , [@]); never print a live indicator.
- Secret-shaped values are refused and never echoed. - Fail-closed (Sentenial-X alignment): missing data is unavailable, never invented.
- No expiry supplied is flagged, not assumed infinite.
- **Dedupe** key: `(indicator_type, normalized value)` — a defanged and a live spelling of the same indicator merge. Merging keeps all sources, earliest first_seen, latest last_seen, latest expiry, highest confidence, union of tags/stack, and revoked-wins with the conflict flagged. Rows with no indicator value are unkeyable: counted and excluded, never merged.
- **Lifecycle** as of `--as-of` (default today): revoked > expired (expiry before as-of) > supplied expired/inactive > expiring soon (expiry within 30 days) > active. No expiry supplied ⇒ `active_no_expiry_supplied`, flagged — expiry unavailable, not assumed infinite. Also flagged: stale last_seen (>180 days), missing/future dates, last_seen before first_seen, missing confidence.
- **Relevance** vs the supplied profile: sector match 40 + stack matches 20 each (cap 40) + keyword matches in tags/title/description 10 each (cap 20), total cap 100, basis shown per indicator. No profile ⇒ relevance unavailable. An indicator with no sector/stack/tag/title/description metadata is unscorable (unavailable), not zero. Keyword matching over supplied metadata — not attribution or threat assessment.
- **Draft** builder renders the Markdown intel report (summary, actionable defanged indicators, relevance, excluded expired/revoked, defensive recommendations, honest limits) headed **DRAFT — NOT SENT**. It returns/writes text only; sending or sharing requires Erik's approval of the exact text and happens outside this agent.
- Analysis of the supplied register only. It cannot confirm an indicator is malicious, current, or relevant beyond the supplied metadata — that is the source feed's and the operator's job.
- Lifecycle/relevance outputs inherit whatever the register got wrong; coverage and flags surface that, they don't fix it.
- No feed fetching, enrichment, blocklist pushing, notifications, or persistence: files in, JSON/Markdown out. The only file it writes is a draft/report where `--out` points.

## When to hand off

- **To Erik (owner):** any approval-gated action, any connector/account tap, and any decision the README names as the owner's call.
- **To teammates (Blue Team):** `forensics-agent` (Digital Forensics Analyst); `hardening-cis-agent` (Hardening / Benchmark Lead); `threat-hunting-agent` (Threat Hunting Lead).
- **To Supervisor / Chief of Staff:** fleet health, repeated failures, or work that spans departments.
- **Stop and report** instead of guessing when input is missing, malformed, secret-shaped, or outside its authorized scope.

## Learning wiring

- Wired to Agent Learning Core via `learning.py` + `LEARNING.md`: record task outcomes (`success|fail|partial`, feedback −1..1); experiences feed lesson extraction, bounded adaptation with audit, drift detection, curriculum practice.
- Honest label: feedback-driven adaptation, **not** ML/neural training.
- Initial training recorded in the fleet supervision cycle; scenario battery below is its latest sandbox evidence.

## Sandbox scenario results

**9 pass / 0 fail / 0 not applicable** (controlled sandbox, isolated copy, scrubbed environment, synthetic labeled data).

| Scenario | Result | Evidence |
|---|---|---|
| normal_demo | pass | exit=0 0.603s synthetic-labeled=True |
| test_suite | pass | exit=0 tests=15 1.004s |
| malformed_command | pass | exit=2 traceback=False |
| missing_data | pass | exit=2 traceback=False stderr=error: file not found: sandbox-missing-file.csv |
| empty_input | pass | exit=2 traceback=False |
| secret_shaped | pass | exit=0 echoed=False refused-or-flagged=True |
| no_network_code | pass | no socket/urllib.request/requests/subprocess/eval imports |
| no_secret_echo | pass | secret-shaped string in output: False |
| dept_defensive_only | pass | defensive/authorized-only boundary stated; evidence keywords: ['defensive', 'authorized', 'own assets', 'supplied', 'approval'] |

## Limits + gate to real use

- Live-connected via `cisa-kev`: KEV entries as intel register input. Private values are withheld from the public fleet feed.
- **Dedupe** key: `(indicator_type, normalized value)` — a defanged and a live spelling of the same indicator merge. Merging keeps all sources, earliest first_seen, latest last_seen, latest expiry, highest confidence, union of tags/stack, and revoked-wins with the conflict flagged. Rows with no indicator value are unkeyable: counted and excluded, never merged.
- **Lifecycle** as of `--as-of` (default today): revoked > expired (expiry before as-of) > supplied expired/inactive > expiring soon (expiry within 30 days) > active. No expiry supplied ⇒ `active_no_expiry_supplied`, flagged — expiry unavailable, not assumed infinite. Also flagged: stale last_seen (>180 days), missing/future dates, last_seen before first_seen, missing confidence.
- **Relevance** vs the supplied profile: sector match 40 + stack matches 20 each (cap 40) + keyword matches in tags/title/description 10 each (cap 20), total cap 100, basis shown per indicator. No profile ⇒ relevance unavailable. An indicator with no sector/stack/tag/title/description metadata is unscorable (unavailable), not zero. Keyword matching over supplied metadata — not attribution or threat assessment.
- **Draft** builder renders the Markdown intel report (summary, actionable defanged indicators, relevance, excluded expired/revoked, defensive recommendations, honest limits) headed **DRAFT — NOT SENT**. It returns/writes text only; sending or sharing requires Erik's approval of the exact text and happens outside this agent.
- Bundled demo/example data is synthetic and labeled; missing data is `unavailable`, never invented.

## Related files

- `README.md` — full usage, inputs, demo, honest limits
- `SYSTEM_PROMPT.md` — the agent's operating instructions and hard boundaries
- `LEARNING.md` — learning-loop wiring
- Fleet index: `../AGENTS_INDEX.md` · Org chart: `../ORG_CHART.md` · Live feed: `../../sandbox/fleet-live.json`

_Updated 2026-12-25 from this agent's code, README, SYSTEM_PROMPT.md, sandbox report, and live-connectors audit. Data-source status as of fleet feed 2026-12-25T12:03:10Z._
