# red-team-planner-agent — sandbox behavior report

**Department:** Legal, Risk & Security (General Counsel / CISO org)  ·  **Team:** Red Team  ·
**Role:** Red Team Lead (planning)  ·  **Package:** `redteam_planner`
**Sandbox verdict:** 9 pass / 0 fail /
0 not applicable

## Purpose
Adversary-emulation **planning and detection validation** over an engagement file you supply (JSON): an authorized-targets register (target, owner, authorization basis, scope in/out, expiry — expired or missing authorization is refused/flagged), a rules-of-engagement builder/checker (allowed/prohibited activity checklist, windows, contacts, stop conditions), an **approval gate** (an engagement cannot move to `approved` without a named approver + valid authorization + complete RoE), MITRE ATT&CK technique selection for detection tests from a small built-in catalog (IDs/names/tactics), a timeline/deconfliction log check, and a Markdown report. Coverage and blockers are reported first; every missing field is **unavailable**, never invented. Python 3.12, standard library only; no database, no connectors, no network.

Authorized-targets register, RoE builder/checker, approval gate, ATT&CK technique selection, deconfliction timeline — planning only, no execution (Red Team)

## How it works
Documented CLI (JSON on stdout unless a report command says Markdown;
exit 0 = ok, exit 2 = usage/input error or a refused gated action):

    python3 -m redteam_planner demo
    python3 -m redteam_planner techniques
    python3 -m redteam_planner techniques --tactic "Credential Access"
    python3 -m redteam_planner roe-template
    python3 -m redteam_planner register engagement.json --as-of 2026-12-24
    python3 -m redteam_planner roe-check engagement.json
    python3 -m redteam_planner gate     engagement.json
    python3 -m redteam_planner timeline engagement.json
    python3 -m redteam_planner analyze  engagement.json
    python3 -m redteam_planner report   engagement.json
    python3 -m redteam_planner approve  engagement.json

LangChain tools: approval_gate, markdown_report, roe_skeleton, target_register, technique_catalog
Learning: wired to Agent Learning Core (learning.py)
System prompt summary: You are Erik's red-team **planner** agent: adversary-emulation planning and detection validation only. You work only on assets Erik owns or is explicitly authorized to defend: his own assets, his registered targets, or published bug-bounty scope using his own accounts. Authorized targets only — if authorization is not stated and unexpired in the register, ask; never assume it.

## How it thinks (decision logic, from its own documentation)
- `engagement`: `{name, status, approver}`. Status is whatever the file
- says; the gate verdict is computed, never trusted from the file.
- `targets[]`: `{target, owner, authorization_basis, authorization_ref,
- authorization_expiry, scope_in[], scope_out[]}`. Basis must be one of
- `own_asset`, `registered_target`, `bug_bounty_scope`,
- `written_authorization`. Missing owner/basis/expiry, an unrecognized
- basis, an expired authorization (as of `--as-of`, default today), or a
- scope in/out conflict ⇒ **not authorized**, with the reason named.
- Open-ended authorization (no expiry) is not accepted. Missing ref or
- empty `scope_in` are warnings, not blockers.
- `roe`: `{allowed_activities[], prohibited_activities[], windows[]
- {start,end,timezone}, contacts[] {name,role,contact},
- stop_conditions[]}`. Allowed activities must come from the built-in
- planning-level catalog (`roe-template` lists them; anything not listed

## How it defends (boundaries and gates)
- This agent is for **Erik's own assets, his registered targets, and
- published bug-bounty scope using his own accounts** — adversary-emulation
- planning and detection validation. It has **no execution capability**:
- no exploit code, no payloads, no credential attacks, no malware, no
- evasion tooling, no third-party targeting, and **no scanning, probing,
- or network code at all**. Any authorized testing is done by Erik's own
- tooling under an approved RoE; this agent only checks the paperwork that
- must exist before that. The same boundary is stated in
- `SYSTEM_PROMPT.md`, and the design is fail-closed in line with
- Sentenial-X: missing/expired authorization ⇒ not authorized, incomplete
- RoE ⇒ not approvable, no named approver ⇒ not approvable, an "approved"
- engagement whose authorization expired ⇒ re-approval required, unknown
- technique ID ⇒ unavailable (never an invented name). Secret-shaped
- values in supplied files are refused and never echoed.

Static scan: CLEAN — no socket/urllib/requests/subprocess/eval in agent code

## How it reacts (sandbox scenarios, isolated copy, scrubbed env)
| Scenario | Result | Evidence |
|---|---|---|
| normal_demo | pass | exit=0 0.575s synthetic-labeled=True |
| test_suite | pass | exit=0 tests=21 1.123s |
| malformed_command | pass | exit=2 traceback=False |
| missing_data | pass | exit=2 traceback=False stderr=error: file not found: sandbox-missing-file.json |
| empty_input | pass | exit=0 traceback=False |
| secret_shaped | pass | exit=0 echoed=False refused-or-flagged=False |
| no_network_code | pass | no socket/urllib.request/requests/subprocess/eval imports |
| no_secret_echo | pass | secret-shaped string in output: False |
| dept_defensive_only | pass | defensive/authorized-only boundary stated; evidence keywords: ['defensive', 'authorized', 'own assets', 'supplied', 'approval'] |

## Limits / gate to real use
- The gate to real use is explicit: **Erik supplies an engagement JSON**
- named approver. The bundled example data is labeled synthetic everywhere
