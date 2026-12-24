# Threat Detection (SOC) Agent

Defensive SOC triage over data **you supply** from systems you own or are
authorized to defend: alert queue with status workflow and assignment,
severity scoring, an IOC register with defanged output, a Sigma-style
detection-rule library with MITRE ATT&CK coverage mapping, false-positive
tracking with a tuning log, and a SOC summary report. Python 3.12,
standard library only; no network, no connectors, no database (state is
one JSON file). Original code, no vendor branding.

## Hard boundary — defensive / authorized only

This agent **only** organizes and reports on alerts, IOCs, and rules the
user supplies. It does not exploit anything, generate payloads, attack
credentials, or scan third parties — and its system prompt
(`SYSTEM_PROMPT.md`) refuses those requests, offering the defensive
alternative instead. IOCs are never resolved, fetched, or contacted;
they are stored and reported defanged (`hxxp://`, `[.]`, `[@]`).
Detection rules are registered and mapped, never executed against a
target. Sentenial-X integration is **fail-closed**: without
`SX_OPERATOR_KEY` in the environment its data is reported unavailable
(the key value is never printed); live reads are not wired here and no
alerts are ever fabricated. The gate to real data is Erik supplying an
export from his own tooling.

## Quick start

```bash
cd ~/workspace/threat-detection-agent
python3 -m threatdetection demo                              # labeled synthetic
python3 -m threatdetection import-alerts alerts.json --state soc.json
python3 -m threatdetection import-alerts alerts.csv  --state soc.json
python3 -m threatdetection queue --state soc.json [--status new] [--assignee erik]
python3 -m threatdetection assign SYN-2 erik --state soc.json
python3 -m threatdetection transition SYN-2 triaged --state soc.json
python3 -m threatdetection transition SYN-2 investigating --state soc.json
python3 -m threatdetection score alerts.json
python3 -m threatdetection ioc-add evil.example.com --state soc.json   # stored, shown defanged
python3 -m threatdetection ioc-list --state soc.json
python3 -m threatdetection ioc-check http://bad.example.net/x
python3 -m threatdetection rules path/to/rules/ --expected T1059.001,T1071.001,T1486 --state soc.json
python3 -m threatdetection tuning-add rule-1 "raised threshold" "FP noise" --state soc.json
python3 -m threatdetection tuning-list --state soc.json
python3 -m threatdetection summary --state soc.json
python3 -m threatdetection report --state soc.json [--format json]
python3 -m threatdetection sentenial-check                   # fail-closed status
python3 -m unittest discover -s tests -v                     # 14 tests
```

JSON on stdout except `report` (Markdown by default). Exit codes: **0**
ok (unavailable values reported in-band), **2** usage/input error with a
clean `error: ...` on stderr.

## Features

- **Alert triage queue** — import JSON (list or `{"alerts": [...]}`) or
  CSV (`# SYNTHETIC` comment labels sample data). Aliases mapped
  (`host`→asset, `owner`→assignee, `technique`→mitre, …), duplicate IDs
  skipped and named, bad rows counted with reasons. Status workflow
  `new → triaged → investigating → contained → resolved → closed`
  (invalid transitions rejected with the allowed set), assignment, and
  per-alert history. Dispositions: `true_positive | false_positive | benign`.
- **Severity scoring** — `0.70·severity_points + 15·confidence +
  15·asset_criticality` (0–100, banded). Missing severity → score
  **unavailable**, never estimated (fail-closed). Missing
  confidence/criticality add 0 and are named in `missing_inputs`.
- **IOC register** — user-supplied hashes (MD5/SHA1/SHA256/SHA512 by hex
  length), IPs, domains, URLs, emails; format-validated, deduplicated,
  and **always output defanged** (hashes shown as-is). Raw values never
  appear in list/report output.
- **Detection rule library** — Sigma-style YAML parsed with the stdlib
  (simple fields only: title/id/status/level/logsource/tags/detection
  keys; no PyYAML). Coverage map by MITRE ATT&CK technique from
  `attack.tXXXX` tags; untagged rules named. Gaps are claimed **only**
  against an `--expected` technique list — without one, full ATT&CK
  coverage is unavailable, not implied.
- **False-positive tracking + tuning log** — per-rule and overall FP
  rate from dispositioned alerts only (none dispositioned → unavailable);
  advisory recommendation when FP rate >50% on ≥4 dispositioned alerts.
  Tuning entries require rule, action, and reason. Nothing auto-tunes.
- **SOC summary** — totals/open/unassigned, by status/severity/assignee,
  open high/critical band, unscored count, MTTR (only from alerts with
  both timestamps, else unavailable), FP stats, IOC counts (defanged),
  rule coverage, tuning count, Sentenial-X fail-closed status.

## LangChain tools

`threatdetection/langchain_tools.py`: `soc_demo`, `triage_file`,
`check_ioc`, `rule_coverage`, `soc_summary_tool`, `sentenial_check` —
JSON strings, `@tool`-wrapped when `langchain_core` is importable, plain
functions otherwise. `SYSTEM_PROMPT` (also `SYSTEM_PROMPT.md`) carries
the hard boundary above.

## Demo (real run on labeled synthetic data)

`python3 -m threatdetection demo` — **synthetic sample data**
(`examples/`, example.com/.net, TEST-NET 192.0.2.0/24, dummy hash), not
real alerts. Rerun 2026-12-24:

- 6 alerts imported, 3 open, 2 unassigned open, 2 open high/critical band,
  1 unscored (missing severity → unavailable, by design)
- Top score SYN-1: **88.5** (critical band); SYN-2: 67.0 (high)
- MTTR **4.0 h** (n=3); overall FP rate **0.3333** (1 FP / 3 dispositioned)
- 4 IOCs (hash_sha256, domain, ip, url), all defanged in output
- 3 rules covering **2** MITRE techniques (T1059.001, T1071.001);
  1 untagged rule named; gaps unavailable without an expected list
- Sentenial-X: fail-closed unavailable (no operator key in env)

## Testing

14 tests, `python3 -m unittest discover -s tests`, stdlib `unittest`:
JSON/CSV import + synthetic labeling, scoring math, missing-severity
unavailability, workflow/assignment/invalid-transition, dedupe + bad-row
counting, IOC classify/defang/dedupe/defanged-only output, Sigma parse +
coverage/gaps/untagged, no-expected-list unavailability, FP stats +
tuning log validation, demo summary numbers, Sentenial-X fail-closed,
CLI state roundtrip + exit codes, LangChain tools as plain functions.

## Honest limits / gates

- **Real data gate:** Erik supplies alert/IOC/rule exports from his own
  systems. No SIEM/EDR/Sentenial-X live connector is built or claimed;
  Sentenial-X stays fail-closed until Erik wires his operator key in a
  separately approved step.
- Sigma parsing is simple-fields only — full Sigma semantics (conditions,
  correlations, modifiers) are not evaluated; rules are never executed.
- Scoring is a transparent triage heuristic, not a risk model; weights
  are stated in every score's `method`.
- Single JSON state file, in-memory queue: right-sized for a small SOC
  queue, not a multi-analyst platform (no auth, no concurrency control).
- Coverage reflects tags on registered rules only; it says nothing about
  whether a rule actually fires correctly in a real SIEM.

## License

MIT — see LICENSE.
