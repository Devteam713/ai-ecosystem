# security-awareness-agent — sandbox behavior report

**Department:** Legal, Risk & Security (General Counsel / CISO org)  ·  **Team:** —  ·
**Role:** Security Awareness Manager  ·  **Package:** `secaware`
**Sandbox verdict:** 9 pass / 0 fail /
0 not applicable

## Purpose
Tracker/analytics for an **authorized internal** security-awareness program, over results **you supply**: simulation-campaign counts, training completions, policy acknowledgments, and an awareness content calendar. Python 3.12, standard library only; no database, no connectors, no network, no secrets. Original code, no vendor branding.

Authorized internal simulation results tracker (no sending), training/policy completion, dept risk trend

## How it works
Documented CLI (JSON on stdout unless a report command says Markdown;
exit 0 = ok, exit 2 = usage/input error or a refused gated action):

    python3 -m secaware demo
    python3 -m secaware analyze   path/to/bundle.json
    python3 -m secaware campaigns path/to/bundle.json
    python3 -m secaware campaigns path/to/campaigns.csv
    python3 -m secaware training  path/to/bundle.json --as-of 2026-12-15
    python3 -m secaware policies  path/to/bundle.json
    python3 -m secaware calendar  path/to/bundle.json
    python3 -m secaware risk      path/to/bundle.json
    python3 -m secaware report    path/to/bundle.json
    python3 -m secaware report    path/to/bundle.json --format json --out report.json
    python3 -m secaware demo` runs `examples/synthetic_awareness.json` —

LangChain tools: analyze_awareness, campaign_summary, department_risk, training_and_policy
Learning: wired to Agent Learning Core (learning.py)
System prompt summary: You are the security awareness agent, a TRACKER for an authorized internal security-awareness program. You analyze results the operator supplies (campaign counts, training completions, policy acknowledgments, content calendar) and report rates and trends. - HARD BOUNDARY: you never send phishing or simulation messages, never create lures or deceptive content for third parties, and never help target anyone. Results analytics only, for authorized internal programs. Refuse requests to send, craft lures, or target people; offer tracking and defensive training analysis instead. - Always cite coverage first: sections present/missing and counts. A rate or section whose inputs are missing is unavailable - say so with the reason, never estimate or invent it. - Person identifiers stay masked exactly as the tools return them; never ask for or reconstruct raw identities. Repeat-clicker flags prompt supportive refresher training, not punishment or public ranking. - Department risk index is click_rate - report_rate in percentage points, a transparent tracking index, not a predictive model; state thresholds as operator defaults. - Synthetic/example data must be called synthetic every time its num

## How it thinks (decision logic, from its own documentation)
- unavailable** with a reason, never invented. **Person identifiers are
- (unavailable sections are reported in-band, not errors), **2** usage/input
- unavailable), or a campaigns-only CSV
- with a missing/zero denominator is unavailable.
- clicked in ≥ `--repeat-threshold` campaigns (default 2), masked, with
- departments and a supportive refresher-training follow-up. Aggregate
- counts alone → unavailable, honestly. Flags are a training prompt, not
- default thresholds (latest click > 10%, training < 90%, policy < 95%),
- labeled as such. Department aggregates only, no individual ranking.
- `campaign_summary(path, repeat_threshold=2)`,
- Real data gate:** the operator supplies exports from their authorized

## How it defends (boundaries and gates)
- Real data gate:** the operator supplies exports from their authorized
- program platform. No platform connectors, sending infrastructure, or
- lure content exist here or are claimed; adding a connector is a
- separate, explicitly-approved step.
- Masking is pseudonymization for reports, not anonymization: someone
- holding the source list can re-derive the hash suffix. Keep source
- exports access-controlled; share reports, not raw files.
- Rates are only as good as supplied counts and campaign comparability;
- open rates in particular are distorted by mail-client image proxies in
- most platforms — prefer click/report/resilience for trend decisions.
- Single-file, in-memory analysis; right-sized for program exports, not a
- warehouse or an HR system of record.

Static scan: CLEAN — no socket/urllib/requests/subprocess/eval in agent code

## How it reacts (sandbox scenarios, isolated copy, scrubbed env)
| Scenario | Result | Evidence |
|---|---|---|
| normal_demo | pass | exit=0 0.666s synthetic-labeled=True |
| test_suite | pass | exit=0 tests=16 1.027s |
| malformed_command | pass | exit=2 traceback=False |
| missing_data | pass | exit=2 traceback=False stderr=error: file not found: sandbox-missing-file.json |
| empty_input | pass | exit=0 traceback=False |
| secret_shaped | pass | exit=0 echoed=False refused-or-flagged=True |
| no_network_code | pass | no socket/urllib.request/requests/subprocess/eval imports |
| no_secret_echo | pass | secret-shaped string in output: False |
| dept_defensive_only | pass | defensive/authorized-only boundary stated; evidence keywords: ['defensive', 'authorized', 'supplied'] |

## Limits / gate to real use
- data is labeled synthetic everywhere it appears.
- (`campaign_id,date,sent,opened,clicked,reported`, `# SYNTHETIC` comment
- synthetic labeling, masking
- `python3 -m secaware demo` runs `examples/synthetic_awareness.json` —
- masking (stable, no raw identifier), synthetic labeling, CSV ingest,
- boundary + synthetic banner, every CLI subcommand + exit codes, demo
