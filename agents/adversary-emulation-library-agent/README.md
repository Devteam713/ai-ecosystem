# Adversary Emulation Library Agent

An ATT&CK-mapped **scenario catalog for adversary-emulation planning and
detection validation**: 18 built-in seed scenarios (technique id/name,
tactic, platforms, validation prerequisites, expected detections, safety
notes), operator scenarios merged from a library file, add/list/search,
relevance scoring against a supplied stack profile, a scenario-pack
builder that exports a detection-validation plan as JSON, and coverage
gaps against a supplied detected-technique list. Missing data is
**unavailable**, never invented. Python 3.12, standard library only; no
database, no connectors, no network — and **no execution capability**.

## Hard boundary — defensive / authorized-only, planning only

Red-team work here means **adversary-emulation planning and detection
validation against Erik's own assets, his registered targets, or
published bug-bounty scope using his own accounts** — nothing else. This
library is **planning/knowledge only**: it contains **no exploit code,
no payloads, no credential attacks, no malware, no evasion tooling, no
step-by-step exploitation instructions, no third-party targeting, and
no network/scanning code**. A scenario says *what to validate and what
detection to expect*; how an authorized exercise is run is the
operator's rules-of-engagement decision, outside this agent. The same
boundary is stated in `SYSTEM_PROMPT.md`, and the design is fail-closed
in line with Sentenial-X: no stack profile ⇒ relevance unavailable, no
supplied detected list ⇒ coverage gaps unavailable (full ATT&CK
coverage is never implied), exported pack cases carry
`authorization_ref: null` until Erik fills in the scope/approval
reference — the Detection Validation Agent refuses them without it.

The gate to real numbers is explicit: **Erik supplies his stack profile
and his detected-technique list** (and optionally his own scenarios).
The bundled profile/detected-list/library examples are labeled
synthetic everywhere they appear.

## Quick start

```bash
cd ~/workspace/adversary-emulation-library-agent
python3 -m adversary_library demo                    # seeds + synthetic profile
python3 -m adversary_library list                    # all scenarios
python3 -m adversary_library list --tactic persistence --platform windows
python3 -m adversary_library list --query phishing
python3 -m adversary_library list --library my-library.json
python3 -m adversary_library relevance --profile stack.json
python3 -m adversary_library pack --profile stack.json --top 5 --out plan.json
python3 -m adversary_library pack --tactic initial-access
python3 -m adversary_library pack --ids ADV-001,ADV-004
python3 -m adversary_library gaps --detected detected.json
python3 -m adversary_library gaps --detected-list T1059.001,T1078
python3 -m adversary_library analyze --profile stack.json --detected detected.json
python3 -m adversary_library report --profile stack.json   # Markdown
python3 -m adversary_library add-scenario --library my-library.json \
    --id CUSTOM-001 --name "Mailbox rule detection check" \
    --technique T1114.003 --tactic collection --platforms email,saas \
    --prerequisites "authorization + scope reference; test mailbox" \
    --expected-detections "forwarding-rule audit event" \
    --safety-notes "test mailbox only; remove rule after"
python3 -m unittest discover -s tests -v             # 14 tests
```

JSON on stdout except `report` (Markdown by default). Exit codes: **0**
ok (unavailable items reported in-band), **2** usage/input error with a
clean `error: ...` on stderr.

## Architecture

```
seed catalog + operator library ─▶ catalog.py    validation, merge,
(JSON)                               │           search, append
supplied stack profile ────────────▶ relevance.py relevance scoring,
supplied detected list ────────────▶             pack builder, gaps
                                     ├─ safety.py  secret-shaped values
                                     │             refused, never echoed;
                                     │             forbidden fields
                                     └─ report.py  analyze() + Markdown
cli.py            argparse subcommands, exit-code contract
langchain_tools.py  6 tools over the same modules (plain functions if
                    langchain_core is absent) + SYSTEM_PROMPT
learning.py / LEARNING.md  Agent Learning Core feedback hook
```

## Definitions and limits

- **Seed scenarios** (`ADV-001`…`ADV-018`) cover initial-access,
  execution, persistence, defense-evasion, credential-access, discovery,
  lateral-movement, command-and-control, exfiltration, and impact.
  Prerequisites are exercise prerequisites (authorization, test
  account/host, telemetry enabled) — never exploitation steps.
- **Operator scenarios**: JSON list or `{"scenarios": [...]}` merged
  after the seeds; duplicate ids refused and named (first kept).
  Required: `scenario_id`, `name`, valid `technique_id` (`Txxxx[.yyy]`).
  Missing tactic/platforms/prerequisites/expected detections/safety
  notes are listed in `missing_fields` and counted, not invented.
- **Relevance**: profile maps platform → weight in [0, 1]
  (`{"windows": 0.9, "linux": 0.4, "cloud": 0.7, "email": 1.0}`, or a
  plain platform list = weight 1.0 each). Scenario relevance =
  `100 × mean weight of its platforms`; platforms absent from the
  profile contribute 0 and are named; no platforms or no profile ⇒
  unavailable. A stated ranking heuristic, not a threat model.
- **Pack builder**: select by `--ids`, `--tactic`, `--platform`,
  `--min-relevance` (needs a profile), `--top N` (relevance-ranked when
  a profile is supplied). Exported cases are shaped for the Detection
  Validation Agent (`case_id`, technique, tactic, expected telemetry
  from expected detections, expected alert, safety notes,
  prerequisites) with **`authorization_ref: null` +
  `authorization_required: true`** — Erik fills in the scope reference;
  until then the receiving agent refuses the case. That refusal is the
  point.
- **Coverage gaps**: claimed **only** against a supplied
  detected-technique list (JSON/CSV/text file or `--detected-list`).
  Output: covered vs gap techniques, gap scenarios, coverage rate over
  *catalog* techniques, per-tactic breakdown, invalid entries named.
  Without a list: unavailable, with reason.
- Secret-shaped values (API keys, tokens, private keys, `password=…`)
  and execution-material fields (`payload`, `exploit`, `command`,
  `script`, …) are refused on intake and never echoed.

## Honest limits

- Planning catalog only. It cannot run an emulation, observe a
  detection, or prove coverage — that is the authorized operator's
  purple-team exercise plus the Detection Validation Agent's records.
- Seed expected-detections are generic defender expectations, not a
  guarantee any given product logs or alerts that way; validate against
  Erik's actual telemetry.
- Relevance/gap numbers inherit whatever the supplied profile/detected
  list got wrong; unknown platforms and invalid entries are named.
- No ticketing, notifications, or multi-user workflow: files in,
  JSON/Markdown out. The only writes are `add-scenario` appending to
  the library file you point at, and `--out` files.

## Learning

Wired to the Agent Learning Core pattern: see `LEARNING.md`.
`python3 learning.py "<task>" success|fail|partial [feedback -1..1]`
records outcomes (feedback-driven adaptation, not ML training).

MIT licensed. Original code, no vendor branding, no secrets.
