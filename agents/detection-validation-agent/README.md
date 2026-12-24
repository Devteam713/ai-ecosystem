# Detection Validation Agent

Purple-team **detection validation over records you supply**: a test-case
register (ATT&CK technique, expected telemetry source, expected alert,
safety notes, authorization reference), recording of supplied observed
results (detected / partial / missed, time-to-detect), detection gap
scoring by tactic and technique, a coverage summary, retest scheduling
with due dates and overdue flags, and a Markdown report. Coverage is
reported first; every missing field is **unavailable**, never invented.
Python 3.12, standard library only; no database, no connectors, no
network — and **no execution capability at all**.

## Hard boundary — defensive / authorized-only

Red-team work here means **adversary-emulation planning and detection
validation against Erik's own assets, his registered targets, or
published bug-bounty scope using his own accounts** — nothing else. This
agent contains **no exploit code, no payloads, no credential attacks, no
malware, no evasion tooling, no third-party targeting, and no
network/scanning code**. It executes nothing: the operator runs any
authorized test with their own tooling and supplies the observed result;
this agent registers, scores, schedules, and reports. The same boundary
is stated in `SYSTEM_PROMPT.md`, and the design is fail-closed in line
with Sentenial-X: **a case without an `authorization_ref` is refused**,
an untested technique is unavailable (not covered), a tactic with no
tested cases has no gap score (not 0), an undated result has no due date.

The gate to real numbers is explicit: **Erik supplies his test-case
register and observed results** from authorized validation work. The
bundled example data is labeled synthetic everywhere it appears; `DV-*`
ids and `SYNTH-AUTH-*` references are invented.

## Quick start

```bash
cd ~/workspace/detection-validation-agent
python3 -m detection_validation demo                 # labeled synthetic
python3 -m detection_validation register cases.json --results results.json
python3 -m detection_validation coverage cases.json --results results.json
python3 -m detection_validation gaps     cases.json --results results.json
python3 -m detection_validation schedule cases.json --results results.json --as-of 2026-12-24
python3 -m detection_validation analyze  cases.json --results results.json
python3 -m detection_validation report   cases.json --results results.json  # Markdown
python3 -m detection_validation report   cases.json --format json --out report.json
python3 -m detection_validation add-case --register reg.json --id DV-100 \
    --technique T1059.001 --tactic execution \
    --expected-telemetry "endpoint process logging" \
    --expected-alert "Suspicious script interpreter" \
    --safety-notes "test host only, harmless marker" \
    --authorization-ref "SCOPE-REF-..."   # required, no exceptions
python3 -m detection_validation record-result --register reg.json \
    --case-id DV-100 --outcome detected --date 2026-12-24 --ttd-minutes 12
python3 -m unittest discover -s tests -v             # 14 tests
```

JSON on stdout except `report` (Markdown by default). Exit codes: **0**
ok (unavailable items reported in-band), **2** usage/input error with a
clean `error: ...` on stderr. CSV registers/results are accepted too
(`# SYNTHETIC` comment labels sample data).

## Architecture

```
cases + supplied results ─▶ register.py  validation (authorization_ref
(JSON/CSV)                    │          required), aliases, coverage
                              ├─ scoring.py   gap score by tactic/technique,
                              │               coverage + time-to-detect
                              ├─ schedule.py  retest due dates, overdue flags
                              ├─ safety.py    secret-shaped values refused,
                              │               never echoed; forbidden fields
                              └─ report.py    analyze() + Markdown rendering
cli.py            argparse subcommands, exit-code contract
langchain_tools.py  4 tools over the same modules (plain functions if
                    langchain_core is absent) + SYSTEM_PROMPT
learning.py / LEARNING.md  Agent Learning Core feedback hook
```

## Schema and definitions

Case fields: `case_id` (required), `technique_id` (required, `Txxxx` or
`Txxxx.yyy`), `authorization_ref` (**required — refused without it**),
`title`, `tactic`, `expected_telemetry`, `expected_alert`,
`safety_notes`, `platform`, `target_scope`, `owner`, `created`,
`retest_interval_days`. Common aliases are mapped (`technique` →
`technique_id`, `auth_ref` → `authorization_ref`, …). Missing
telemetry/alert/safety/tactic are counted in coverage and listed per
case, not invented. Duplicate case ids: first kept, duplicate refused
and named.

Result fields: `case_id`, `outcome` (`detected | partial | missed`),
`run_date`, `time_to_detect_minutes` (or `started_at`/`detected_at`
timestamps, from which TTD is computed and labeled), `observer`,
`alert_ref`, `notes`. A `missed` result's TTD is discarded (a miss has
no detection time). Results for unknown cases are named as unmatched.

- **Gap scoring**: latest result per case wins (retests supersede).
  detected=1, partial=0.5, missed=0; `detection_rate` = mean over
  *tested* cases; `gap_score = 100 × (1 − rate)`, per tactic and per
  technique. Untested cases are excluded and named; a group with zero
  tested cases reports rate/gap as unavailable. This is a stated
  bookkeeping formula, **not** a risk quantification.
- **Coverage**: tested/untested, detected/partial/missed counts,
  techniques/tactics with cases vs actually tested, and time-to-detect
  median/mean/max over detected/partial results that supplied a TTD
  (n reported; none supplied ⇒ unavailable with reason).
- **Retest schedule**: due = last run date + interval (per-case
  `retest_interval_days`, else `--interval-days`, default 90). A latest
  outcome of missed/partial caps the interval at 30 days
  (fix-and-retest sooner). Never-run cases are due now (`overdue`,
  reason `never_run`); a latest result with no `run_date` is
  `unavailable`. Due within 14 days ⇒ `due_soon`. Calendar days only.

## Honest limits

- Records analysis only. It cannot run a test, observe a detection, or
  prove a control works — that is the authorized operator's purple-team
  exercise. A "detected" here means *the operator recorded detected*.
- Coverage claims extend only to techniques with a case **and** a
  supplied result. Everything else is unavailable, not covered.
- Gap/TTD numbers inherit whatever the supplied records got wrong;
  refused/unmatched rows are named so that is visible.
- No ticketing, notifications, or multi-user workflow: files in,
  JSON/Markdown out. The only writes are `add-case` / `record-result`
  appending to the register file you point at, and `report --out`.
- Secret-shaped values (API keys, tokens, private keys, `password=…`)
  and execution-material fields (`payload`, `exploit`, `command`, …)
  are refused on intake and never echoed.

## Learning

Wired to the Agent Learning Core pattern: see `LEARNING.md`.
`python3 learning.py "<task>" success|fail|partial [feedback -1..1]`
records outcomes (feedback-driven adaptation, not ML training).

MIT licensed. Original code, no vendor branding, no secrets.
