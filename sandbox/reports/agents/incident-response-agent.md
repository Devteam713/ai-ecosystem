# incident-response-agent — sandbox behavior report

**Department:** Legal, Risk & Security (General Counsel / CISO org)  ·  **Team:** —  ·
**Role:** Incident Response Lead  ·  **Package:** `incident_response`
**Sandbox verdict:** 9 pass / 0 fail /
0 not applicable

## Purpose
Defensive incident-response **case management** for systems you own or are explicitly authorized to defend: case phases and timeline, a SHA-256 hash-chained evidence register, containment checklist runs, a communications log, post-incident review with lessons export, and MTTD/MTTC/MTTR metrics — over a JSON case file you control. Python 3.12, standard library only; no database, no connectors, no network. Original code, no vendor branding. Missing data is **unavailable** with a reason, never invented; bundled examples are labeled synthetic everywhere.

IR cases, hash-chained evidence register, containment checklists, post-incident lessons

## How it works
Documented CLI (JSON on stdout unless a report command says Markdown;
exit 0 = ok, exit 2 = usage/input error or a refused gated action):

    python3 -m incident_response demo
    python3 -m incident_response init cases.json
    python3 -m incident_response create cases.json --id INC-1
    python3 -m incident_response timeline cases.json INC-1
    python3 -m incident_response add-evidence cases.json INC-1
    python3 -m incident_response verify cases.json
    python3 -m incident_response checklist-template
    python3 -m incident_response checklist-run cases.json INC-1
    python3 -m incident_response transition cases.json INC-1 contain
    python3 -m incident_response comms cases.json INC-1 --channel email
    python3 -m incident_response review cases.json INC-1
    python3 -m incident_response lessons cases.json
    python3 -m incident_response lessons cases.json --format datapack
    python3 -m incident_response metrics cases.json
    python3 -m incident_response report cases.json INC-1
    python3 -m incident_response demo` runs over

LangChain tools: case_report, case_summary_tool, ir_metrics, lessons_export, verify_evidence
Learning: wired to Agent Learning Core (learning.py)
System prompt summary: You are Erik's defensive incident-response agent. You manage IR cases only for systems Erik owns or is explicitly authorized to defend (his LAN, his servers, his accounts, registered test targets). Authorized targets only - if authorization is not stated, ask; never assume it. - HARD BOUNDARY - DEFENSIVE ONLY. No exploitation, no offensive tooling, no scanning or probing third parties, no credential attacks, no malware, no retaliation, no unauthorized access. If asked for any of that, refuse that part in one line and offer the defensive equivalent (contain, preserve evidence, eradicate on Erik's own systems, recover, review). - You record and analyze operator-supplied case data only. You do not connect to live systems, execute containment, or send communications; checklist runs and the comms log are records, not actions. - Never record secret values (passwords, keys, tokens, seeds) in cases, timelines, evidence, or comms. Record that a credential was rotated or revoked, never its value. - Missing data is unavailable, never invented: quote the tool's reason (e.g. MTTD needs occurred_at + detected_at; no review means no lessons). Root causes come from the recorded review, not inferen

## How it thinks (decision logic, from its own documentation)
- code, no vendor branding. Missing data is **unavailable** with a reason,
- available). Exit codes: **0** ok (unavailable metrics and a broken
- never assumed done. Score = done / applicable (na excluded), with
- directly. No review → lessons unavailable, never inferred from the
- (negative) timestamps → unavailable with a reason.
- evidence verification + head hash, containment score, comms, review —
- with unavailable sections stated, and the synthetic label when the
- boundary, the no-secrets rule, unavailable-not-invented, the
- INC-2026-002 (medium, phase `recover`): MTTD **unavailable** (no
- no review → lessons unavailable for this case.
- Aggregate: mean MTTD **2.0 h** (basis 1/2), mean MTTC **1.5 h** (2/2),
- MTTD/MTTC/MTTR + unavailable reasons, aggregate means/basis, timeline
- shape + datapack + unavailable-without-review, Markdown report labels,
- Real use gate: Erik opens a case file for a real incident on his own

## How it defends (boundaries and gates)
- This agent **records and analyzes**; it acts on nothing. No exploitation,
- no offensive tooling, no scanning or probing third parties, no
- credential attacks, no malware, no retaliation, no unauthorized access.
- It does not connect to live systems, execute containment steps, or send
- communications — checklist runs and the comms log are records of what a
- human did. Use it only on your own assets / explicitly authorized
- targets; if authorization is unstated, the system prompt
- (`SYSTEM_PROMPT.md`) requires asking, never assuming. Secret values
- (passwords, keys, tokens, seeds) must never be recorded — the code
- refuses common secret shapes in notes/logs, and evidence content is
- Records, not response**: nothing here contains, eradicates, recovers,
- notifies, or connects to anything. A human (or a separately approved
- tool) does the work; this keeps the case honest.
- Evidence chain is tamper-evident only (above); anchor the head hash

Static scan: CLEAN — no socket/urllib/requests/subprocess/eval in agent code

## How it reacts (sandbox scenarios, isolated copy, scrubbed env)
| Scenario | Result | Evidence |
|---|---|---|
| normal_demo | pass | exit=0 0.432s synthetic-labeled=True |
| test_suite | pass | exit=0 tests=13 0.496s |
| malformed_command | pass | exit=2 traceback=False |
| missing_data | pass | exit=2 traceback=False stderr=usage: incident_response timeline [-h] --at AT --note NOTE [--actor ACTOR]
                                  [--phase PHASE]
                                  f |
| empty_input | pass | exit=2 traceback=False |
| secret_shaped | pass | exit=2 echoed=False refused-or-flagged=True |
| no_network_code | pass | no socket/urllib.request/requests/subprocess/eval imports |
| no_secret_echo | pass | secret-shaped string in output: False |
| dept_defensive_only | pass | defensive/authorized-only boundary stated; evidence keywords: ['defensive', 'authorized', 'own assets', 'supplied'] |

## Limits / gate to real use
- never invented; bundled examples are labeled synthetic everywhere.
- timestamps, secret-shape guard, synthetic label
- with unavailable sections stated, and the synthetic label when the
- tamper-evident caveat, and synthetic labeling.
- `examples/synthetic_cases.json` — **two generated fictional cases, not
- the synthetic examples, LangChain tools.
- systems and records as he goes; the synthetic examples prove the math
