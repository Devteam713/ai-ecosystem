# Special Ops Agent

Defensive security operations for **Erik's own assets only** — asset
inventory + exposure register, hardening checklist runs, incident
response playbook tracking, a threat intel log from supplied sources,
tabletop exercise scoring, and Sentenial-X report summarization.
Python 3.12, standard library only; no database, no connectors, no
network. Original code, no vendor branding.

## Authorized targets only — defensive only

This agent works exclusively on assets Erik owns or is explicitly
authorized to defend (his LAN, his servers, his registered test
targets). It contains **no offensive tooling**: no exploitation, no
scanning or probing of third parties (or of anything — it reads files
the operator supplies), no credential attacks, no retaliation. If
authorization for a target is not stated, the agent asks; it never
assumes it. This boundary is also stated in `SYSTEM_PROMPT.md`.

The gate to real numbers is explicit: **Erik supplies the files**
(inventory export, checklist results, incident timeline, intel from his
sources, tabletop decisions, exported Sentenial-X reports). Nothing
here connects to live systems or claims to; bundled examples are
labeled synthetic everywhere they appear.

## Quick start

```bash
cd ~/workspace/special-ops-agent
python3 -m specops demo                                   # labeled synthetic sample
python3 -m specops assets    path/to/assets.csv           # exposure register
python3 -m specops hardening path/to/checklist.json --as-of 2026-12-24
python3 -m specops checklist-template                     # CIS-style template
python3 -m specops incident  path/to/incidents.json       # phases, MTTD/MTTR
python3 -m specops intel     path/to/indicators.csv --as-of 2026-12-24
python3 -m specops tabletop  scenario.json --decisions decisions.json
python3 -m specops sentenial path/to/sentenial-reports/   # supplied files only
python3 -m unittest discover -s tests -v                  # 15 tests
```

JSON on stdout. Exit codes: **0** ok (unavailable results are reported
in-band, not errors), **2** usage/input error with a clean `error: ...`
on stderr.

## Architecture

```
supplied files ─▶ io_utils.py   CSV/JSON parsing, synthetic labeling,
                                date/timestamp parsing
                  ├─ assets.py     inventory + exposure score/gaps
                  ├─ hardening.py  CIS-style checklist score/overdue
                  ├─ incident.py   IR phases, timeline, MTTD/MTTR
                  ├─ intel.py      confidence + staleness aging
                  ├─ tabletop.py   injects, decisions, rubric score
                  └─ sentenial.py  counts from supplied report JSON/MD
cli.py            argparse subcommands, exit-code contract
langchain_tools.py  6 tools over the same modules (plain functions if
                    langchain_core is absent) + SYSTEM_PROMPT
learning.py / LEARNING.md  fleet learning hook, AGENT="special-ops-agent"
```

Design invariant: **missing data is unavailable, never invented.**
MTTD without both timestamps, a missing Sentenial-X report directory,
an all-`na` checklist score — each returns unavailable with the reason,
and the system prompt requires quoting it.

## Features and definitions

- **Asset inventory + exposure register** (CSV/JSON: `name, type,
  owner, exposure, criticality, controls` with controls `;`-separated).
  Exposure score 0–100 = base (internet 50 / internal 20 / isolated 5)
  + criticality (low 5 / medium 10 / high 20 / critical 30) − 5 per
  recognized control (mfa, patching, backup, logging, encryption,
  least_privilege; credit capped at −20), clamped. Every asset shows
  its score math and control gaps; the register adds average/max, band
  counts, internet-facing and unassigned-owner lists, and most common
  gaps. A triage ranking over supplied inventory — **not** a
  vulnerability scan or risk quantification.
- **Hardening checklist runs**: items with `result` pass/fail/na,
  category, owner, due_date, evidence. Score % = pass/(pass+fail);
  `na` excluded and reported. Overdue = due before `--as-of` and not
  pass/na, with days overdue. The bundled 12-item template is
  **CIS-style, not an official CIS Benchmark** — no CIS compliance or
  CIS score is claimed. Results are operator-attested; nothing probes
  a host.
- **Incident response playbook tracker**: phases detect → contain →
  eradicate → recover → lessons → closed, advancing exactly one step
  (skips/backward moves rejected). Timeline entries are timestamped
  and sorted, with per-entry durations. MTTD = detected − occurred;
  MTTR = recovered − detected (closed_at fallback, labeled). Missing
  timestamps → unavailable with reason; means state their basis
  (n of N incidents).
- **Threat intel log**: indicators from sources Erik supplies
  (`indicator, type, source, confidence, first_seen/last_seen,
  expires_at`). Confidence is low/medium/high as labeled by the
  source. Staleness vs `--as-of`: fresh ≤7d, aging 8–30d, stale >30d,
  expired past `expires_at`. Actionable = fresh/aging + medium/high
  confidence. No feeds are fetched and no indicator is looked up.
- **Tabletop exercise runner**: scenario injects each carry a rubric
  (criterion + points); logged decisions claim `criteria_met`.
  Unknown criteria are reported, never credited; unanswered injects
  score 0 and are listed. Grade bands: ≥85 strong, ≥65 adequate,
  ≥40 needs work, else critical gaps. A tabletop score is rehearsal
  evidence, not proof of readiness.
- **Sentenial-X integration notes**: point `sentenial` at a directory
  of exported report files; it counts JSON/MD files, parse failures,
  alert/finding/event list lengths, and severity/status tallies found
  in the JSON. It does **not** connect to Sentenial-X, call any API,
  or need an operator key. Absent/empty directory → `available:
  false` with the reason, never zero alerts.

## LangChain tools

`specops/langchain_tools.py`: `asset_exposure(path)`,
`hardening_score(path, as_of)`, `incident_summary(path)`,
`intel_log(path, as_of)`, `tabletop_score(scenario, decisions)`,
`sentenial_report_summary(directory)` — JSON strings, wrapped with
`@tool` when `langchain_core` is importable, plain functions otherwise
(it is absent on this VM, so plain functions are what the tests ran).
`SYSTEM_PROMPT` (also `SYSTEM_PROMPT.md`) enforces authorized-targets-
only, defensive-only, unavailable-not-invented, CIS-style labeling, and
synthetic labeling.

## Demo (real run on labeled synthetic data)

`python3 -m specops demo` runs every module on `examples/` —
**generated sample data, not Erik's real assets/incidents/intel/
Sentenial-X output** (see `examples/README.md`; intel IPs are RFC 5737
documentation ranges). Fixed `--as-of 2026-12-24` for reproducibility.
Rerun 2026-12-24:

- Assets: 6 synthetic assets, average exposure **43.33**, max **70**
  (public-website: 50 internet + 30 critical − 10 controls); bands
  critical 1 / high 2 / medium 2 / low 1; `least_privilege` missing on
  all 6, `backup` on 4; 1 unassigned owner (old-test-box, score 55)
- Hardening: 3 pass / 2 fail / 1 na → **60.0%**; 1 overdue
  (H-02 default accounts, 14 days overdue at 2026-12-24)
- Incidents: 2 synthetic; mean MTTD **2.0h**, mean MTTR **24.0h**
  (basis 1/2 each — INC-2 lacks occurred/recovered timestamps and is
  reported unavailable, not estimated); phases lessons 1, contain 1
- Intel: 4 indicators — fresh 1, aging 1, stale 1, expired 1;
  **2 actionable**
- Tabletop: **35/50 points = 70.0%**, grade "adequate"; INJ-3
  unanswered
- Sentenial-X sample reports: 2 files (1 JSON parsed, 1 MD),
  **4 items** (3 alerts + 1 finding), severities critical/high/
  medium/low ×1 each, status open 3 / closed 1; the demo also runs a
  deliberately missing directory → `available: false`

## Testing

15 tests, `python3 -m unittest discover -s tests`, stdlib `unittest`,
all hand-checked: exposure scoring (70 and capped-credit 5) + register
averages/validation, checklist score with `na` exclusion + overdue
days + all-`na` null score, IR one-step phase transitions (skip and
backward rejected) + MTTD 2h/MTTR 24h + timeline durations +
missing-timestamp unavailability, intel staleness bands
(fresh/aging/stale/expired, low-confidence not actionable), tabletop
40% rubric score with unknown criteria uncredited and unanswered
injects, Sentenial-X count parsing + parse-failure reporting +
missing/empty directory unavailability, every CLI subcommand + exit
codes, demo numbers on the synthetic examples, LangChain tools as
plain functions, learning hook agent name.

## Honest limits / gates

- **Real data gate:** Erik supplies the files. No live connectors
  (Sentenial-X API, intel feeds, scanners, cloud inventories) are
  built or claimed; adding one is a separate, explicitly-approved
  step with its own credentials and authorized-target statement.
- Exposure score is a transparent triage formula, not CVSS, not a
  scan, not loss quantification; control presence is as attested in
  the inventory, not verified.
- Checklist is CIS-style only; passing it is not CIS compliance and
  says nothing about controls not on the list.
- MTTD/MTTR quality is bounded by the timestamps recorded; small-n
  means are labeled with their basis and are not benchmarks.
- Intel confidence is the source's label, taken as-is; staleness
  bands are a stated convention, not a decay model.
- Tabletop rubric points are scenario-author judgment; the score
  measures decisions against that rubric only.
- Sentenial-X summary counts what is in the supplied files; report
  schema changes can shift which keys are counted (list keys and
  severity/status fields are named in `sentenial.py`).
- Single-machine, in-memory, file-in/JSON-out: right-sized for
  operator exports, not a SIEM/SOAR.

## License

MIT — see LICENSE.
