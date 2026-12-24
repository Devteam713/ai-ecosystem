# Threat Intelligence Agent

Defensive management of a **threat-intel register you supply**
(JSON/CSV): intake with dedupe, IOC lifecycle review
(active / expiring soon / expired / revoked, with expiry and staleness
flags), relevance scoring against a supplied asset profile
(sector/stack/keywords), and an approval-gated Markdown intel report
draft. Coverage is reported first; every missing field is
**unavailable**, never invented. Indicators are **defanged in all
output** (`evil-login[.]example`, `hxxps://…`, `sender[@]bad[.]example`).
Python 3.12, standard library only; no database, no connectors, no
network.

## Hard boundary — defensive, authorized-target only

This agent is for **Erik's own assets, his registered targets, and
published bug-bounty scope using his own accounts** — intel triage,
lifecycle hygiene, relevance review, and reporting. It contains **no
exploit code, no payloads, no credential attacks, no malware, no
evasion tooling, and no scanning/probing/network code**, and it never
targets third parties. It **fetches no feeds and never looks up,
resolves, or contacts an indicator** — the register is a file Erik
already has, and the asset profile is one he supplies. Secret-shaped
values in supplied files are refused and never echoed. Report drafts
are **approval-gated and never sent** by this agent; Erik approves the
exact text before any sharing. The same boundary is stated in
`SYSTEM_PROMPT.md`, and the design is fail-closed in line with
Sentenial-X: no expiry supplied is flagged (not assumed infinite), no
profile means relevance unavailable (not zero), revoked wins over
active on conflict, expired/revoked indicators are excluded from the
actionable list.

Blue-team complement to the existing cyber agents (threat detection
watches supplied telemetry; vulnerability hunter triages scanner
findings; this agent manages the intel register itself and drafts
reports from it) — no duplicate function.

The gate to real numbers is explicit: **Erik supplies an intel register
export** (and optionally his asset profile). The bundled example data
is labeled synthetic everywhere it appears; indicators are invented
(`.example` domains, a TEST-NET-3 address, a patterned hash) and are
not real intel.

## Quick start

```bash
cd ~/workspace/threat-intelligence-agent
python3 -m threat_intel demo                                   # labeled synthetic sample
python3 -m threat_intel intake    intel.json --as-of 2026-12-24
python3 -m threat_intel lifecycle intel.csv  --as-of 2026-12-24
python3 -m threat_intel relevance intel.json --profile profile.json
python3 -m threat_intel relevance intel.json --sector cybersecurity --stack linux,python --keywords phishing
python3 -m threat_intel analyze   intel.json --profile profile.json
python3 -m threat_intel draft     intel.json --profile profile.json   # Markdown, NOT sent
python3 -m threat_intel draft     intel.json --out draft.md           # local file only
python3 -m threat_intel report    intel.json --format json --out report.json
# Odd headers? Map them explicitly (canonical=your_column):
python3 -m threat_intel intake odd.csv --map indicator_value=ioc
python3 -m unittest discover -s tests -v
```

JSON on stdout except `draft`/`report` (Markdown by default). Exit
codes: **0** ok (unavailable items are reported in-band, not errors),
**2** usage/input error with a clean `error: ...` on stderr.

## Architecture

```
supplied register ─▶ ingest.py     aliases + --map, coverage, secret refusal,
(JSON/CSV)                            type inference (labeled), defanging
                     ├─ register.py dedupe (type + value), revoked-wins merge
                     ├─ lifecycle.py active/expiring/expired/revoked, flags
                     ├─ relevance.py sector/stack/keyword scoring vs profile
                     └─ report.py   analyze() + approval-gated Markdown draft
cli.py               argparse subcommands, exit-code contract
langchain_tools.py   4 tools over the same modules (plain functions if
                     langchain_core is absent) + SYSTEM_PROMPT
learning.py / LEARNING.md  Agent Learning Core feedback hook
safety.py            secret-shape refusal + IOC defanging/refanging (keys only)
```

## Intake schema

Canonical fields: `indicator_type, indicator_value, source,
confidence, first_seen, last_seen, expiry, status, tags, sector,
stack, title, description`. Auto-detection matches common aliases
(`ioc/observable` → indicator_value, `feed/provider` → source,
`expires/valid_until` → expiry, …; full table in `ingest.ALIASES`).
Headers are normalized, CSV `#` comment lines are skipped (a
`# SYNTHETIC` comment labels the dataset synthetic in every output),
delimiters are sniffed. JSON accepts a list of objects or
`{"indicators"|"intel"|"iocs"|"results"|"data"|"records": [...]}`.
A supplied asset profile is a JSON object
`{"name", "sector", "stack": [...], "keywords": [...]}` or the
equivalent CLI flags.

Normalization rules, stated plainly:

- Indicator values may arrive defanged or live; either way they are
  **defanged in every output**. The refanged form exists only as an
  internal dedupe key and is never printed. Hash indicators (32/40/64
  hex) print as-is — they are not navigable.
- A missing indicator type is inferred only from an obvious shape
  (IPv4, URL, email, hash length, CVE id, domain) and labeled
  `inferred_from_shape`; otherwise type is unavailable.
- Confidence accepts 0–1, 0–100, or `high/medium/low` (mapped
  85/60/30, labeled). Out-of-range or unrecognized confidence is
  unavailable, never guessed.
- Rows with a secret-shaped field name or value are refused (counted
  by pattern category only, value never echoed).

## Dedupe, lifecycle, relevance, draft — definitions and limits

- **Dedupe** key: `(indicator_type, normalized value)` — a defanged
  and a live spelling of the same indicator merge. Merging keeps all
  sources, earliest first_seen, latest last_seen, latest expiry,
  highest confidence, union of tags/stack, and revoked-wins with the
  conflict flagged. Rows with no indicator value are unkeyable:
  counted and excluded, never merged.
- **Lifecycle** as of `--as-of` (default today): revoked > expired
  (expiry before as-of) > supplied expired/inactive > expiring soon
  (expiry within 30 days) > active. No expiry supplied ⇒
  `active_no_expiry_supplied`, flagged — expiry unavailable, not
  assumed infinite. Also flagged: stale last_seen (>180 days),
  missing/future dates, last_seen before first_seen, missing
  confidence.
- **Relevance** vs the supplied profile: sector match 40 + stack
  matches 20 each (cap 40) + keyword matches in tags/title/description
  10 each (cap 20), total cap 100, basis shown per indicator. No
  profile ⇒ relevance unavailable. An indicator with no
  sector/stack/tag/title/description metadata is unscorable
  (unavailable), not zero. Keyword matching over supplied metadata —
  not attribution or threat assessment.
- **Draft** builder renders the Markdown intel report (summary,
  actionable defanged indicators, relevance, excluded expired/revoked,
  defensive recommendations, honest limits) headed **DRAFT — NOT
  SENT**. It returns/writes text only; sending or sharing requires
  Erik's approval of the exact text and happens outside this agent.

## Honest limits

- Analysis of the supplied register only. It cannot confirm an
  indicator is malicious, current, or relevant beyond the supplied
  metadata — that is the source feed's and the operator's job.
- Lifecycle/relevance outputs inherit whatever the register got wrong;
  coverage and flags surface that, they don't fix it.
- No feed fetching, enrichment, blocklist pushing, notifications, or
  persistence: files in, JSON/Markdown out. The only file it writes is
  a draft/report where `--out` points.

## Learning

Wired to the Agent Learning Core pattern: see `LEARNING.md`.
`python3 learning.py "<task>" success|fail|partial [feedback -1..1]`
records outcomes (feedback-driven adaptation, not ML training).

MIT licensed. Original code, no vendor branding, no secrets.
