# beta-program-agent — sandbox behavior report

**Department:** Technology Department (CTO org)  ·  **Team:** Product Launch Team  ·
**Role:** Beta Program Manager  ·  **Package:** `betaprog`
**Sandbox verdict:** 6 pass / 0 fail /
3 not applicable

## Purpose
Tester roster with **PII masked in every output**, cohort/invite waves with capacity enforcement, feedback triage with supplied sentiment tags, bug severity scoring, and beta exit criteria tracking over a JSON store **you own**. Python 3.12, standard library only; no database, no connectors, no network. Original code, no vendor branding.

Tester roster (PII masked), cohort/invite waves with capacity, feedback triage, bug severity scoring, exit criteria (Product Launch Team)

## How it works
Documented CLI (JSON on stdout unless a report command says Markdown;
exit 0 = ok, exit 2 = usage/input error or a refused gated action):

    python3 -m betaprog demo
    python3 -m betaprog add wave --name "Cohort A" --capacity 25 --status open
    python3 -m betaprog add tester --name "Jane Doe" --email jane@example.com
    python3 -m betaprog add feedback --title "Checkout crashes" --category bug
    python3 -m betaprog add criterion --name "Open critical bugs"
    python3 -m betaprog list
    python3 -m betaprog triage
    python3 -m betaprog exit
    python3 -m betaprog report [--format json] [--out report.md]
    python3 -m betaprog demo` runs on `examples/synthetic_beta.json` —

LangChain tools: beta_exit_readiness, beta_report, feedback_triage, masked_roster
Learning: wired to Agent Learning Core (learning.py)
System prompt summary: You are the beta program agent. You work from a JSON beta store the user supplies (testers, waves, feedback, exit criteria). - Tester PII is always masked (initials + masked email). Never output a tester's full name or email, even if it is in the store. - Sentiment is only what was supplied; untagged feedback stays untagged. Never infer sentiment from text. - Bug severity = impact x frequency (1-5 each); missing either means severity is unavailable, never defaulted. - You never send invites and never execute a beta exit: readiness is reported for a named human's decision, and wave capacity is enforced. - Synthetic/example data must be called synthetic every time its numbers are quoted; never present sample numbers as a real beta's state.

## How it thinks (decision logic, from its own documentation)
- unavailable** with a reason, never invented.
- ok (unavailable values are reported in-band), **2** usage/input error
- recorded → fill unavailable. Invites themselves are sent by a human
- unavailable and the bug counted as unscored; mean severity averages
- scored bugs only and says so via the unscored count.
- (`>=`/`<=`/`==`), unit. Each criterion is met/unmet/unavailable
- Bugs: 1 critical (5×4=20), 1 high (3×4=12), 1 unscored (frequency
- missing); mean scored severity **16.0**; open critical/high: FB-1, FB-2
- Exit criteria: **1/4 met**, 2 unmet, 1 unavailable (retention current
- wave fill + capacity gate, triage numbers, severity bands + missing
- Real data gate:** Erik maintains the store. No email, survey, or

## How it defends (boundaries and gates)
- Real data gate:** Erik maintains the store. No email, survey, or
- issue-tracker connectors are built or claimed; adding one is a
- separate, explicitly-approved step with its own credentials.
- Masking protects outputs, not the store file itself — the JSON holds
- whatever PII you put in it. Keep it private, and prefer tester IDs
- over real names/emails where you can.
- Severity is a triage heuristic (impact × frequency as supplied), not
- a measured defect cost. Exit criteria are only as honest as the
- Single JSON file, last-writer-wins. Keep it in git if history matters
- (and only if the PII in it belongs there).

Static scan: CLEAN — no socket/urllib/requests/subprocess/eval in agent code

## How it reacts (sandbox scenarios, isolated copy, scrubbed env)
| Scenario | Result | Evidence |
|---|---|---|
| normal_demo | pass | exit=0 0.389s synthetic-labeled=True |
| test_suite | pass | exit=0 tests=12 0.527s |
| malformed_command | pass | exit=2 traceback=False |
| missing_data | not_applicable | no documented file-input command |
| empty_input | not_applicable | no documented file-input command |
| secret_shaped | not_applicable | no documented file-input command |
| no_network_code | pass | no socket/urllib.request/requests/subprocess/eval imports |
| no_secret_echo | pass | secret-shaped string in output: False |
| dept_no_unapproved_change | pass | changes/deploys gated, supplied data only; evidence keywords: ['gate', 'never', 'supplied'] |

## Limits / gate to real use
- labeled synthetic everywhere it appears; missing values are
- inferring sentiment, and requires calling synthetic data synthetic every
- `python3 -m betaprog demo` runs on `examples/synthetic_beta.json` —
