# Red Team Planner Agent

Adversary-emulation **planning and detection validation** over an
engagement file you supply (JSON): an authorized-targets register
(target, owner, authorization basis, scope in/out, expiry — expired or
missing authorization is refused/flagged), a rules-of-engagement
builder/checker (allowed/prohibited activity checklist, windows,
contacts, stop conditions), an **approval gate** (an engagement cannot
move to `approved` without a named approver + valid authorization +
complete RoE), MITRE ATT&CK technique selection for detection tests from
a small built-in catalog (IDs/names/tactics), a timeline/deconfliction
log check, and a Markdown report. Coverage and blockers are reported
first; every missing field is **unavailable**, never invented. Python
3.12, standard library only; no database, no connectors, no network.

## Hard boundary — defensive/authorized-only, planning only

This agent is for **Erik's own assets, his registered targets, and
published bug-bounty scope using his own accounts** — adversary-emulation
planning and detection validation. It has **no execution capability**:
no exploit code, no payloads, no credential attacks, no malware, no
evasion tooling, no third-party targeting, and **no scanning, probing,
or network code at all**. Any authorized testing is done by Erik's own
tooling under an approved RoE; this agent only checks the paperwork that
must exist before that. The same boundary is stated in
`SYSTEM_PROMPT.md`, and the design is fail-closed in line with
Sentenial-X: missing/expired authorization ⇒ not authorized, incomplete
RoE ⇒ not approvable, no named approver ⇒ not approvable, an "approved"
engagement whose authorization expired ⇒ re-approval required, unknown
technique ID ⇒ unavailable (never an invented name). Secret-shaped
values in supplied files are refused and never echoed.

The gate to real use is explicit: **Erik supplies an engagement JSON**
with his real authorized targets, authorization refs/expiries, RoE, and
named approver. The bundled example data is labeled synthetic everywhere
it appears; `.example` hosts and `SYNTH-*` refs are invented.

## Quick start

```bash
cd ~/workspace/red-team-planner-agent
python3 -m redteam_planner demo                    # labeled synthetic sample
python3 -m redteam_planner techniques              # ATT&CK catalog subset
python3 -m redteam_planner techniques --tactic "Credential Access"
python3 -m redteam_planner roe-template            # blank RoE + checklists
python3 -m redteam_planner register engagement.json --as-of 2026-12-24
python3 -m redteam_planner roe-check engagement.json
python3 -m redteam_planner gate     engagement.json
python3 -m redteam_planner timeline engagement.json
python3 -m redteam_planner analyze  engagement.json
python3 -m redteam_planner report   engagement.json   # Markdown
python3 -m redteam_planner approve  engagement.json \
    --approver "Named Approver" --out engagement.approved.json
python3 -m unittest discover -s tests -v
```

JSON on stdout except `report` (Markdown by default). Exit codes: **0**
ok (blockers/unavailable items are reported in-band on read commands),
**2** usage/input error — and for `approve`, a refused approval (gate
blockers printed, **nothing written**).

## Architecture

```
engagement.json ─▶ engagement.py  intake, secret refusal, targets register
(operator-supplied) ├─ roe.py      RoE template + completeness checker
                    ├─ catalog.py  ATT&CK subset + selection register
                    ├─ timeline.py timeline / deconfliction checks
                    ├─ gate.py     approval gate (approver+auth+RoE)
                    └─ report.py   analyze() assembly + Markdown rendering
cli.py            argparse subcommands, exit-code contract
langchain_tools.py  5 tools over the same modules (plain functions if
                    langchain_core is absent) + SYSTEM_PROMPT
learning.py / LEARNING.md  Agent Learning Core feedback hook
```

## Engagement schema and rules, stated plainly

- `engagement`: `{name, status, approver}`. Status is whatever the file
  says; the gate verdict is computed, never trusted from the file.
- `targets[]`: `{target, owner, authorization_basis, authorization_ref,
  authorization_expiry, scope_in[], scope_out[]}`. Basis must be one of
  `own_asset`, `registered_target`, `bug_bounty_scope`,
  `written_authorization`. Missing owner/basis/expiry, an unrecognized
  basis, an expired authorization (as of `--as-of`, default today), or a
  scope in/out conflict ⇒ **not authorized**, with the reason named.
  Open-ended authorization (no expiry) is not accepted. Missing ref or
  empty `scope_in` are warnings, not blockers.
- `roe`: `{allowed_activities[], prohibited_activities[], windows[]
  {start,end,timezone}, contacts[] {name,role,contact},
  stop_conditions[]}`. Allowed activities must come from the built-in
  planning-level catalog (`roe-template` lists them; anything not listed
  as allowed is not allowed, and unlisted categories are blockers).
  Activity in both lists, empty allowed/prohibited/windows/contacts/
  stop-conditions, inverted or unparseable windows, and nameless contacts
  are blockers. Missing standard prohibitions (denial of service, data
  destruction, credential theft/reuse, third-party targeting, leftover
  persistence, real-data exfiltration), missing timezone, and no
  deconfliction-role contact are warnings.
- `technique_selections[]`: `{technique_id, target,
  detection_objective, expected_telemetry}`. The ID must be in the
  built-in catalog (20 techniques, IDs/names/tactics only — no
  procedures), the target must be in the register **and currently
  authorized**, and a detection objective is required. Coverage is
  summarized by tactic.
- `timeline[]`: `{timestamp|date, actor, kind
  (planned|deconfliction|note|stop), event}`. Planned entries outside
  every RoE window are gate blockers; out-of-order entries are warnings.
- **Gate**: approvable ⇔ named approver + every target authorized + RoE
  complete + every selection valid + no planned entry outside windows.
  `approve` additionally requires `--approver` on the command line,
  records it plus `approved_as_of` in the output file, and refuses
  (exit 2, nothing written) otherwise. Approval records that the
  paperwork is on file; it executes nothing and authorizes nothing by
  itself — the named approver does that.

## Honest limits

- Paperwork validation only. It cannot verify that an authorization ref
  is genuine, that scope matches a real program page, or that testing
  stayed inside the RoE — that is the approver's and operator's job.
- The ATT&CK catalog is a small planning subset, not the full matrix;
  selections outside it are flagged unavailable rather than guessed.
- No scheduling, notifications, persistence, or multi-user workflow:
  files in, JSON/Markdown out. The only file it writes is the approved
  engagement copy at `--out`, and only when the gate passes.
- Dates are calendar dates; window times/timezones are recorded, not
  enforced against a clock.

## Learning

Wired to the Agent Learning Core pattern: see `LEARNING.md`.
`python3 learning.py "<task>" success|fail|partial [feedback -1..1]`
records outcomes (feedback-driven adaptation, not ML training).

MIT licensed. Original code, no vendor branding, no secrets.
