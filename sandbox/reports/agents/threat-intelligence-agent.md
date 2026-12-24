# threat-intelligence-agent — sandbox behavior report

**Department:** Legal, Risk & Security (General Counsel / CISO org)  ·  **Team:** Blue Team  ·
**Role:** Threat Intelligence Analyst  ·  **Package:** `threat_intel`
**Sandbox verdict:** 9 pass / 0 fail /
0 not applicable

## Purpose
Defensive management of a **threat-intel register you supply** (JSON/CSV): intake with dedupe, IOC lifecycle review (active / expiring soon / expired / revoked, with expiry and staleness flags), relevance scoring against a supplied asset profile (sector/stack/keywords), and an approval-gated Markdown intel report draft. Coverage is reported first; every missing field is **unavailable**, never invented. Indicators are **defanged in all output** (`evil-login[.]example`, `hxxps://…`, `sender[@]bad[.]example`). Python 3.12, standard library only; no database, no connectors, no network.

Supplied intel register, IOC lifecycle/expiry, relevance scoring, defanged report drafts — no feed fetching (Blue Team)

## How it works
Documented CLI (JSON on stdout unless a report command says Markdown;
exit 0 = ok, exit 2 = usage/input error or a refused gated action):

    python3 -m threat_intel demo
    python3 -m threat_intel intake    intel.json --as-of 2026-12-24
    python3 -m threat_intel lifecycle intel.csv  --as-of 2026-12-24
    python3 -m threat_intel relevance intel.json --profile profile.json
    python3 -m threat_intel relevance intel.json --sector cybersecurity --stack linux,python --keywords phishing
    python3 -m threat_intel analyze   intel.json --profile profile.json
    python3 -m threat_intel draft     intel.json --profile profile.json
    python3 -m threat_intel draft     intel.json --out draft.md
    python3 -m threat_intel report    intel.json --format json --out report.json
    python3 -m threat_intel intake odd.csv --map indicator_value=ioc

LangChain tools: analyze_intel, intel_draft, lifecycle_review, relevance_scoring
Learning: wired to Agent Learning Core (learning.py)
System prompt summary: You are Erik's defensive threat-intelligence agent. You work only on assets Erik owns or is explicitly authorized to defend: his own assets, his registered targets, or published bug-bounty scope using his own accounts. Authorized targets only — if authorization is not stated, ask; never assume it.

## How it thinks (decision logic, from its own documentation)
- Canonical fields: `indicator_type, indicator_value, source,
- confidence, first_seen, last_seen, expiry, status, tags, sector,
- stack, title, description`. Auto-detection matches common aliases
- (`ioc/observable` → indicator_value, `feed/provider` → source,
- `expires/valid_until` → expiry, …; full table in `ingest.ALIASES`).
- Headers are normalized, CSV `#` comment lines are skipped (a
- `# SYNTHETIC` comment labels the dataset synthetic in every output),
- delimiters are sniffed. JSON accepts a list of objects or
- `{"indicators"|"intel"|"iocs"|"results"|"data"|"records": [...]}`.
- A supplied asset profile is a JSON object
- `{"name", "sector", "stack": [...], "keywords": [...]}` or the
- Normalization rules, stated plainly:
- Indicator values may arrive defanged or live; either way they are
- defanged in every output**. The refanged form exists only as an

## How it defends (boundaries and gates)
- This agent is for **Erik's own assets, his registered targets, and
- published bug-bounty scope using his own accounts** — intel triage,
- lifecycle hygiene, relevance review, and reporting. It contains **no
- exploit code, no payloads, no credential attacks, no malware, no
- evasion tooling, and no scanning/probing/network code**, and it never
- targets third parties. It **fetches no feeds and never looks up,
- resolves, or contacts an indicator** — the register is a file Erik
- already has, and the asset profile is one he supplies. Secret-shaped
- values in supplied files are refused and never echoed. Report drafts
- are **approval-gated and never sent** by this agent; Erik approves the
- exact text before any sharing. The same boundary is stated in
- `SYSTEM_PROMPT.md`, and the design is fail-closed in line with
- Sentenial-X: no expiry supplied is flagged (not assumed infinite), no
- profile means relevance unavailable (not zero), revoked wins over

Static scan: CLEAN — no socket/urllib/requests/subprocess/eval in agent code

## How it reacts (sandbox scenarios, isolated copy, scrubbed env)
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

## Limits / gate to real use
- is labeled synthetic everywhere it appears; indicators are invented
- `# SYNTHETIC` comment labels the dataset synthetic in every output),
- defensive recommendations, honest limits) headed **DRAFT — NOT
