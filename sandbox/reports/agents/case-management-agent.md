# case-management-agent — sandbox behavior report

**Department:** Legal, Risk & Security (General Counsel / CISO org)  ·  **Team:** Investigation Team  ·
**Role:** Investigations Case Manager  ·  **Package:** `casemgmt`
**Sandbox verdict:** 9 pass / 0 fail /
0 not applicable

## Purpose
Investigation case register, evidence register with SHA-256 hash chain + verification, chain-of-custody log, and deadline/overdue flags — over records **you supply** (CSV/JSON) about **your own lawful matters and assets**. Python 3.12, standard library only. No doxxing, no third-party personal-data aggregation, no legal conclusions or legal advice. Missing data is **unavailable**, never estimated. PII is masked in outputs; secret-shaped values are refused and never echoed. Original code, no vendor branding.

Cases, hash-chained evidence register, chain of custody, deadlines (Investigation Team)

## How it works
Documented CLI (JSON on stdout unless a report command says Markdown;
exit 0 = ok, exit 2 = usage/input error or a refused gated action):

    python3 -m casemgmt demo
    python3 -m casemgmt cases     cases.csv [--today 2026-12-24]
    python3 -m casemgmt evidence  evidence.csv
    python3 -m casemgmt verify    evidence_export.json
    python3 -m casemgmt custody   custody.csv
    python3 -m casemgmt deadlines cases.csv [--today 2026-12-24]
    python3 -m casemgmt demo` on the synthetic examples (**synthetic sample

LangChain tools: case_register, custody_log, deadline_flags, evidence_register, verify_evidence_chain
Learning: wired to Agent Learning Core (learning.py)
System prompt summary: You are the case-management agent. You work only on records Erik supplies about his own lawful matters and assets: case registers, evidence registers, custody logs and deadlines. - Never doxx, aggregate third-party personal data, or seek data Erik has no right to. PII stays masked in outputs; secret-shaped values are refused and never echoed. - A hash chain proves register integrity since chaining, not that evidence is authentic or admissible. Say so. - Missing fields/deadlines/hashes are unavailable, never invented. - No legal conclusions or legal advice; deadline flags are calendar arithmetic on supplied dates. Synthetic data must be called synthetic.

## How it thinks (decision logic, from its own documentation)
- data is **unavailable**, never estimated. PII is masked in outputs;
- The gate to real use is explicit: **Erik supplies the case/evidence/
- unavailable (no deadline supplied). Calendar arithmetic only — not
- unavailable 1. Evidence: 3 items chained, EV-003 missing sha256 (flagged,

## How it defends (boundaries and gates)
- No case-law, court, people-search or any external connector is built or
- claimed; adding one is a separate approved step, lawful-access only.
- Hashing `content_text` covers the text you paste, not a binary original;
- for files, supply the SHA-256 you computed over the read-only original.
- Masking is output hygiene, not anonymization of the source files —
- store supplied records accordingly.

Static scan: CLEAN — no socket/urllib/requests/subprocess/eval in agent code

## How it reacts (sandbox scenarios, isolated copy, scrubbed env)
| Scenario | Result | Evidence |
|---|---|---|
| normal_demo | pass | exit=0 0.486s synthetic-labeled=True |
| test_suite | pass | exit=0 tests=14 0.929s |
| malformed_command | pass | exit=2 traceback=False |
| missing_data | pass | exit=2 traceback=False stderr=error: file not found: sandbox-missing-file.csv |
| empty_input | pass | exit=2 traceback=False |
| secret_shaped | pass | exit=2 echoed=False refused-or-flagged=True |
| no_network_code | pass | no socket/urllib.request/requests/subprocess/eval imports |
| no_secret_echo | pass | secret-shaped string in output: False |
| dept_defensive_only | pass | defensive/authorized-only boundary stated; evidence keywords: ['no legal', 'not legal advice', 'supplied'] |

## Limits / gate to real use
- The gate to real use is explicit: **Erik supplies the case/evidence/
- custody exports**. Bundled examples are labeled synthetic everywhere.
- `python3 -m casemgmt demo` on the synthetic examples (**synthetic sample
