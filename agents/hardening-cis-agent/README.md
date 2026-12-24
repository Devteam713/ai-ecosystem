# Hardening / CIS Benchmark Agent

Defensive hardening **scoring over config-check results you supply**
(JSON/CSV) against a built-in checklist catalog of paraphrased generic
controls: per-host and per-category hardening scores, a remediation
backlog prioritized by severity + exposure, trend between two supplied
snapshots, and a Markdown report. Coverage is reported first; every
missing field is **unavailable**, never invented. Python 3.12,
standard library only; no database, no connectors, no network.

The catalog is original, paraphrased generic guidance with this
agent's own `HC-*` control IDs — **not verbatim CIS Benchmark text**,
and not affiliated with or endorsed by CIS.

## Hard boundary — defensive, authorized-target only

This agent is for **Erik's own assets, his registered targets, and
published bug-bounty scope using his own accounts** — hardening
assessment, remediation planning, and reporting. It contains **no
exploit code, no payloads, no credential attacks, no malware, no
evasion tooling, and no scanning/probing/network code**, and it never
targets third parties. It **applies no changes and runs no checks**:
config-check results come from Erik's own authorized tooling, this
agent only scores the exported file, and remediation guidance is for
the owner to apply in their own change process. Secret-shaped values
in supplied files are refused and never echoed; indicator-like values
are defanged in output. The same boundary is stated in
`SYSTEM_PROMPT.md`, and the design is fail-closed in line with
Sentenial-X: an unassessed control is unavailable (not compliant, not
failed), an unknown result is unavailable (not pass), unknown exposure
ranks as internet-facing, a missing baseline makes trend unavailable.

Blue-team complement to the existing cyber agents (vulnerability
hunter triages scanner findings; network defense reviews firewall/DNS/
segmentation exports; this agent scores configuration-hardening
posture) — no duplicate function.

The gate to real numbers is explicit: **Erik supplies a config-check
results export** (host, control_id, result, …), optionally a second
earlier snapshot for trend. The bundled example data is labeled
synthetic everywhere it appears; hosts are `.example` names and every
result is invented.

## Quick start

```bash
cd ~/workspace/hardening-cis-agent
python3 -m hardening_cis demo                        # labeled synthetic sample
python3 -m hardening_cis catalog                     # built-in control catalog
python3 -m hardening_cis catalog --category authentication --severity critical
python3 -m hardening_cis intake  results.json
python3 -m hardening_cis score   results.csv
python3 -m hardening_cis backlog results.json
python3 -m hardening_cis trend   baseline.json current.json
python3 -m hardening_cis analyze results.json --baseline baseline.json
python3 -m hardening_cis report  results.json --baseline baseline.json  # Markdown
python3 -m hardening_cis report  results.json --format json --out report.json
# Odd headers? Map them explicitly (canonical=your_column):
python3 -m hardening_cis intake odd.csv --map host=box,control_id=ref
python3 -m unittest discover -s tests -v
```

JSON on stdout except `report` (Markdown by default). Exit codes: **0**
ok (unavailable items are reported in-band, not errors), **2**
usage/input error with a clean `error: ...` on stderr.

## Architecture

```
supplied results ─▶ ingest.py    aliases + --map, coverage, secret refusal
(JSON/CSV)          ├─ catalog.py 27 paraphrased generic controls (HC-*)
                    ├─ scoring.py dedupe (host+control), scores host/category
                    ├─ backlog.py fails prioritized severity x exposure
                    ├─ trend.py   two-snapshot transitions + score deltas
                    └─ report.py  analyze() assembly + Markdown rendering
cli.py              argparse subcommands, exit-code contract
langchain_tools.py  4 tools over the same modules (plain functions if
                    langchain_core is absent) + SYSTEM_PROMPT
learning.py / LEARNING.md  Agent Learning Core feedback hook
safety.py           secret-shape refusal + indicator defanging
```

## Intake schema

Canonical fields: `host, control_id, result, exposure, checked_at,
evidence, owner`. Auto-detection matches common aliases
(`hostname/asset` → host, `check_id/rule_id` → control_id,
`status/outcome` → result, `scan_date` → checked_at, …; full table in
`ingest.ALIASES`). Headers are normalized (case/space/hyphen
insensitive), CSV `#` comment lines are skipped (a `# SYNTHETIC`
comment labels the dataset synthetic in every output), delimiters are
sniffed. JSON accepts a list of objects or
`{"results"|"checks"|"controls"|"data"|"records": [...]}`.

Normalization rules, stated plainly:

- Result normalizes to `pass | fail | na` (`compliant`→pass,
  `noncompliant`→fail, `not_applicable`/`exempt`→na, …). Anything else
  is unavailable with the raw value flagged — never assumed pass.
- Exposure normalizes to `internet | internal | isolated`; anything
  else is unavailable (raw value kept), never guessed.
- Control IDs match the catalog case-insensitively. An unknown ID is
  counted, its category/severity stay unavailable, and a fail on it is
  unrankable — never assumed low severity.
- Rows with a secret-shaped field name or value are refused (counted
  by pattern category only, value never echoed).

## Scoring, backlog, trend — definitions and limits

- **Dedupe** key: `(host, control_id)`; latest `checked_at` wins
  (undated never beats dated), conflicts flagged. Rows missing host or
  control_id are unkeyable: counted and excluded, never merged.
- **Score** = `pass / (pass + fail) × 100` per host, per category, and
  overall. `na` and unavailable results are excluded from the
  denominator and counted separately; zero denominator ⇒ score
  unavailable, not 0 or 100. A severity-weighted score (critical 4,
  high 3, medium 2, low 1) is reported alongside. Catalog controls
  with no supplied result for a host are listed as not assessed
  (unavailable), so a 100% score over 3 of 27 controls reads as such.
- **Backlog** = supplied `fail` results, priority =
  `severity_weight × exposure_factor` (internet 1.5, internal 1.0,
  isolated 0.6, unknown 1.5 fail-closed + flag). Triage ordering, not
  risk quantification. Guidance text is generic; applying it is the
  owner's act.
- **Trend** compares two supplied snapshots per host+control:
  improved (fail→pass), regressed (pass→fail), unchanged, na
  transitions, new/missing entries, and score deltas. A control
  missing from the current snapshot is unavailable, not assumed fixed.

## Honest limits

- Analysis of supplied results only. It cannot check a configuration,
  confirm a result is true, or verify a fix — that is the authorized
  check tooling's and the operator's re-check's job.
- Scores are only as complete as the supplied export; coverage and
  not-assessed lists surface gaps, they don't fill them.
- The catalog is a generic checklist, not a CIS Benchmark and not a
  compliance certification against any standard.
- No ticketing, notifications, persistence, or change application:
  files in, JSON/Markdown out. The only file it writes is a report
  where `--out` points.

## Learning

Wired to the Agent Learning Core pattern: see `LEARNING.md`.
`python3 learning.py "<task>" success|fail|partial [feedback -1..1]`
records outcomes (feedback-driven adaptation, not ML training).

MIT licensed. Original code, no vendor branding, no secrets.
