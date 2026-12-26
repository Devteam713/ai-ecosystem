# fraud-investigation-agent — sandbox behavior report

**Department:** Legal, Risk & Security (General Counsel / CISO org)  ·  **Team:** Investigation Team  ·
**Role:** Fraud Investigator  ·  **Package:** `fraudinv`
**Sandbox verdict:** 9 pass / 0 fail /
0 not applicable

## Purpose
Supplied-transaction anomaly flags (velocity, round amounts, duplicates, below-threshold "structuring" pattern), pattern analysis, loss quantification from supplied amounts, and a referral-packet **draft** — over transactions **you supply** about **your own accounts and assets**. Python 3.12, standard library only. Every flag is a **labeled heuristic meaning "review"**, never a finding that fraud occurred, never an inference of intent, and no legal conclusions. No doxxing, no third-party personal-data aggregation. Missing data is **unavailable**, never estimated. Counterparties/PII are masked in outputs; secret-shaped values are refused and never echoed. Original code, no vendor branding.

Supplied-transaction anomaly heuristics, pattern analysis, loss quantification, referral draft (Investigation Team)

## How it works
Documented CLI (JSON on stdout unless a report command says Markdown;
exit 0 = ok, exit 2 = usage/input error or a refused gated action):

    python3 -m fraudinv demo
    python3 -m fraudinv analyze  transactions.csv [--threshold 10000] [--velocity-count 5] [--velocity-hours 24]
    python3 -m fraudinv patterns transactions.csv
    python3 -m fraudinv loss     transactions.csv
    python3 -m fraudinv referral transactions.csv
    python3 -m fraudinv demo` on the synthetic examples (**synthetic sample

LangChain tools: anomaly_flags, loss_quantification, pattern_analysis, referral_packet_draft
Learning: wired to Agent Learning Core (learning.py)
System prompt summary: You are the fraud-investigation agent. You work only on transactions Erik supplies about his own accounts and assets. - Every anomaly flag (velocity, round amount, duplicate, below-threshold pattern) is a labeled heuristic meaning 'review' — never a finding that fraud occurred, never an inference of intent, no legal conclusions. - Never doxx or aggregate third-party personal data. Counterparties and PII stay masked; secret-shaped values are refused and never echoed. - Flagged gross is not proven loss; loss comes only from supplied loss_amount values, otherwise it is unavailable. - Referral packets are DRAFT_NOT_SENT; you never send anything. Synthetic data must be called synthetic.

## How it thinks (decision logic, from its own documentation)
- below-threshold "structuring" pattern), pattern analysis, loss
- personal-data aggregation. Missing data is **unavailable**, never
- The gate to real use is explicit: **Erik supplies the transaction export**
- (same party+amount+date), `below_threshold_pattern` (≥3 amounts in
- [90%, 100%) of `--threshold` within 7 days, same party). All four have
- never assumed to be loss; without `loss_amount`, loss is unavailable.
- possible_duplicate 2, round_amount 2, below_threshold_pattern 3. Flagged
- Heuristic thresholds are defaults, not regulatory definitions; a
- below-threshold pattern alone proves nothing about intent.

## How it defends (boundaries and gates)
- No bank, bureau, people-search or any external connector is built or
- claimed; adding one is a separate approved step, lawful-access only.
- Heuristic thresholds are defaults, not regulatory definitions; a
- below-threshold pattern alone proves nothing about intent.
- Masking is output hygiene, not anonymization of the source export —
- store supplied records accordingly. Preserve originals read-only with
- hashes (case-management-agent evidence register) before any referral.

Static scan: CLEAN — no socket/urllib/requests/subprocess/eval in agent code

## How it reacts (sandbox scenarios, isolated copy, scrubbed env)
| Scenario | Result | Evidence |
|---|---|---|
| normal_demo | pass | exit=0 0.473s synthetic-labeled=True |
| test_suite | pass | exit=0 tests=15 0.589s |
| malformed_command | pass | exit=2 traceback=False |
| missing_data | pass | exit=2 traceback=False stderr=error: file not found: sandbox-missing-file.csv |
| empty_input | pass | exit=2 traceback=False |
| secret_shaped | pass | exit=2 echoed=False refused-or-flagged=True |
| no_network_code | pass | no socket/urllib.request/requests/subprocess/eval imports |
| no_secret_echo | pass | secret-shaped string in output: False |
| dept_defensive_only | pass | defensive/authorized-only boundary stated; evidence keywords: ['no legal', 'supplied'] |

## Limits / gate to real use
- The gate to real use is explicit: **Erik supplies the transaction export**
- from his own account. Bundled examples are labeled synthetic everywhere.
- `python3 -m fraudinv demo` on the synthetic examples (**synthetic sample
