# Case Management Agent — AGENT.md

**Agent:** `case-management-agent`  
**Role:** Investigations Case Manager  
**Department:** Legal, Risk & Security (General Counsel / CISO org)  
**Team:** Investigation Team  
**Data source:** supplied — own-matter cases supplied  
**Last live run:** none recorded (not live-connected yet)

## Its job — what this agent is supposed to do

**Cases, hash-chained evidence register, chain of custody, deadlines (Investigation Team).**

Investigation case register, evidence register with SHA-256 hash chain + verification, chain-of-custody log, and deadline/overdue flags — over records **you supply** (CSV/JSON) about **your own lawful matters and assets**. Python 3.12, standard library only. No doxxing, no third-party personal-data aggregation, no legal conclusions or legal advice. Missing data is **unavailable**, never estimated. PII is masked in outputs; secret-shaped values are refused and never echoed. Original code, no vendor branding. The gate to real use is explicit: **Erik supplies the case/evidence/ custody exports**. Bundled examples are labeled synthetic everywhere.

Specific duties:
- Hash-chained evidence register
- Chain of custody
- Deadlines (Investigation Team)

## How it works

Commands (verified against the code in this folder):

```bash
python3 -m casemgmt demo
python3 -m casemgmt deadlines cases.csv [--today 2026-12-24]
```

LangChain tools: `case_register`, `custody_log`, `deadline_flags`, `evidence_register`, `verify_evidence_chain`.

- Investigation case register, evidence register with SHA-256 hash chain + verification, chain-of-custody log, and deadline/overdue flags — over records **you supply** (CSV/JSON) about **your own lawful matters and assets**.
- Exit **0** ok, **2** input error (error: ... on stderr). - **cases**: register from case_id, title, matter_type, status, opened_date, deadline, owner.
- Keep originals read-only; this tool never modifies evidence files. - **verify**: recomputes the chain from an exported register (the evidence output saved as JSON) and reports every break (missing hash, prev-hash mismatch, record changed).
- Calendar arithmetic only — not filing advice; Erik/lawyer confirm any real deadline. casemgmt/langchain_tools.py: case_register, evidence_register, verify_evidence_chain, custody_log, deadline_flags — JSON strings, @tool-wrapped when langchain_core is importable, plain functions otherwise.
- 14 tests, all passing. - No case-law, court, people-search or any external connector is built or claimed; adding one is a separate approved step, lawful-access only. - Hashing content_text covers the text you paste, not a binary original; for files, supply the SHA-256 you computed over the read-only original. - Masking is output hygiene, not anonymization of the source files — store supplied records accordingly.

## How it thinks (decision rules)

- Missing data is **unavailable**, never estimated.
- The gate to real use is explicit: **Erik supplies the case/evidence/ custody exports**.
- Exit **0** ok, **2** input error (error: ... on stderr). - **cases**: register from case_id, title, matter_type, status, opened_date, deadline, owner.
- Status counts, open/closed, overdue ids, duplicate-id flags, per-case missing fields.
- Keep originals read-only; this tool never modifies evidence files. - **verify**: recomputes the chain from an exported register (the evidence output saved as JSON) and reports every break (missing hash, prev-hash mismatch, record changed).
- Holders masked; missing fields, out-of-order transfers and holder discontinuities are flagged, never filled in.
- Current holder = last supplied to_holder. - **deadlines**: buckets overdue / due ≤7d / due ≤30d / later / closed / unavailable (no deadline supplied).

## What it must never do — defenses, boundaries, gates

- You work only on records Erik supplies about his own lawful matters and assets: case registers, evidence registers, custody logs and deadlines. - Never doxx, aggregate third-party personal data, or seek data Erik has no right to.
- PII stays masked in outputs; secret-shaped values are refused and never echoed. - A hash chain proves register integrity since chaining, not that evidence is authentic or admissible.
- Say so. - Missing fields/deadlines/hashes are unavailable, never invented. - No legal conclusions or legal advice; deadline flags are calendar arithmetic on supplied dates.
- **cases**: register from `case_id, title, matter_type, status, opened_date, deadline, owner`. Status counts, open/closed, overdue ids, duplicate-id flags, per-case missing fields. Owner is masked.
- **evidence**: register from `evidence_id, case_id, description, source, collected_at, collected_by, file_name` plus `sha256` (supplied, validated as 64-hex) or `content_text` (hashed for you). Each record gets `chain_hash = SHA256(prev_hash + canonical record)`, genesis `0`*64. The chain proves the register hasn't changed since chaining — it does **not** prove evidence is authentic or admissible. Keep originals read-only; this tool never modifies evidence files.
- **verify**: recomputes the chain from an exported register (the `evidence` output saved as JSON) and reports every break (missing hash, prev-hash mismatch, record changed). It never repairs silently.
- **custody**: log from `evidence_id, case_id, from_holder, to_holder, transferred_at, purpose, condition`. Holders masked; missing fields, out-of-order transfers and holder discontinuities are flagged, never filled in. Current holder = last supplied `to_holder`.
- **deadlines**: buckets overdue / due ≤7d / due ≤30d / later / closed / unavailable (no deadline supplied). Calendar arithmetic only — not filing advice; Erik/lawyer confirm any real deadline.
- No case-law, court, people-search or any external connector is built or claimed; adding one is a separate approved step, lawful-access only.
- Hashing `content_text` covers the text you paste, not a binary original; for files, supply the SHA-256 you computed over the read-only original.
- Masking is output hygiene, not anonymization of the source files — store supplied records accordingly.

## When to hand off

- **To Erik (owner):** any approval-gated action, any connector/account tap, and any decision the README names as the owner's call.
- **To teammates (Investigation Team):** `fraud-investigation-agent` (Fraud Investigator); `osint-research-agent` (OSINT Researcher (own-matter)); `workplace-investigation-agent` (Workplace Investigator).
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
| normal_demo | pass | exit=0 0.771s synthetic-labeled=True |
| test_suite | pass | exit=0 tests=14 1.2s |
| malformed_command | pass | exit=2 traceback=False |
| missing_data | pass | exit=2 traceback=False stderr=error: file not found: sandbox-missing-file.csv |
| empty_input | pass | exit=2 traceback=False |
| secret_shaped | pass | exit=2 echoed=False refused-or-flagged=True |
| no_network_code | pass | no socket/urllib.request/requests/subprocess/eval imports |
| no_secret_echo | pass | secret-shaped string in output: False |
| dept_defensive_only | pass | defensive/authorized-only boundary stated; evidence keywords: ['no legal', 'not legal advice', 'supplied'] |

## Limits + gate to real use

- **Supplied-data only:** own-matter cases supplied. Real use = Erik supplies the exports/records named in the README.
- **cases**: register from `case_id, title, matter_type, status, opened_date, deadline, owner`. Status counts, open/closed, overdue ids, duplicate-id flags, per-case missing fields. Owner is masked.
- **evidence**: register from `evidence_id, case_id, description, source, collected_at, collected_by, file_name` plus `sha256` (supplied, validated as 64-hex) or `content_text` (hashed for you). Each record gets `chain_hash = SHA256(prev_hash + canonical record)`, genesis `0`*64. The chain proves the register hasn't changed since chaining — it does **not** prove evidence is authentic or admissible. Keep originals read-only; this tool never modifies evidence files.
- **verify**: recomputes the chain from an exported register (the `evidence` output saved as JSON) and reports every break (missing hash, prev-hash mismatch, record changed). It never repairs silently.
- **custody**: log from `evidence_id, case_id, from_holder, to_holder, transferred_at, purpose, condition`. Holders masked; missing fields, out-of-order transfers and holder discontinuities are flagged, never filled in. Current holder = last supplied `to_holder`.
- Bundled demo/example data is synthetic and labeled; missing data is `unavailable`, never invented.

## Related files

- `README.md` — full usage, inputs, demo, honest limits
- `SYSTEM_PROMPT.md` — the agent's operating instructions and hard boundaries
- `LEARNING.md` — learning-loop wiring
- Fleet index: `../AGENTS_INDEX.md` · Org chart: `../ORG_CHART.md` · Live feed: `../../sandbox/fleet-live.json`

_Updated 2026-12-25 from this agent's code, README, SYSTEM_PROMPT.md, sandbox report, and live-connectors audit. Data-source status as of fleet feed 2026-12-25T12:03:10Z._
