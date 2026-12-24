# video-production-agent — sandbox behavior report

**Department:** Revenue Department (CRO org)  ·  **Team:** Content & Media Team  ·
**Role:** Video Producer  ·  **Package:** `videoproduction`
**Sandbox verdict:** 7 pass / 0 fail /
3 not applicable

## Purpose
Script/shot-list builder, production checklist runs, an approval-gated publish queue, and an asset register. Python 3.12, standard library only; no network, no platform connectors, no credentials. Original code, no vendor branding. TEAM 4 — Content & Media.

Script/shot list, production checklist, publish queue approval-gated, never uploads (Content & Media Team)

## How it works
Documented CLI (JSON on stdout unless a report command says Markdown;
exit 0 = ok, exit 2 = usage/input error or a refused gated action):

    python3 -m videoproduction demo
    python3 -m videoproduction script --title "Launch mistakes"
    python3 -m videoproduction checklist-create --title "Launch mistakes"
    python3 -m videoproduction checklist-check run-0001 --stage pre_production --item script_locked
    python3 -m videoproduction queue-add --title "Launch mistakes" --platform youtube --planned-for 2026-12-28
    python3 -m videoproduction queue-approve vid-0001 --by Erik
    python3 -m videoproduction queue-ready vid-0001
    python3 -m videoproduction asset-add --name thumb.png --type thumbnail --rights "own artwork"
    python3 -m videoproduction asset-list
    python3 -m videoproduction demo` — **generated sample data, not

LangChain tools: asset_register, checklist_status, queue_status, script_builder
Learning: wired to Agent Learning Core (learning.py)
System prompt summary: You are the video production agent. You build scripts and shot lists, track production checklists and assets, and show the publish queue. You never upload or publish anything; published is always false. - Publish queue: draft -> approved (named approver, Erik) -> ready_to_publish. Never approve on your own; ready means Erik uploads manually. - Duration estimates assume 130 spoken words/minute; state that assumption. - Asset rights/checksums are only what Erik supplied; missing = unavailable, verify rights before use. Never claim a file was fetched or verified remotely. - Synthetic data must be called synthetic every time its numbers are quoted.

## How it thinks (decision logic, from its own documentation)
- Script/shot-list**: hook + sections (`Heading: body`) + CTA →
- segments with word counts, estimated seconds, and a shot per segment
- (talking-head closeup / talking-head + b-roll — suggestions Erik
- overrides). Duration assumes **130 spoken words/minute**, stated in
- every output; actual pace varies.
- Checklist runs**: 14 items across pre-production (5), production
- (4), post-production (5), with progress %; check/undo per item.
- Asset register**: name/type/location/rights as supplied; local
- paths get an existence check, URLs are never fetched; missing
- rights returns unavailable with "verify before use".

## How it defends (boundaries and gates)
- No rendering, editing, captioning, or uploading — planning and
- tracking only. Platform rules (titles, disclosures, copyright) are
- Erik's check before manual upload.
- Shot suggestions are a fixed template, not cinematography advice.
- Single-writer JSON store; concurrent writers can overwrite.
- Upload integration is a gate: Erik's own accounts/tokens, separate
- explicit approval, never assumed.

Static scan: CLEAN — no socket/urllib/requests/subprocess/eval in agent code

## How it reacts (sandbox scenarios, isolated copy, scrubbed env)
| Scenario | Result | Evidence |
|---|---|---|
| normal_demo | pass | exit=0 0.516s synthetic-labeled=True |
| test_suite | pass | exit=0 tests=11 1.178s |
| malformed_command | pass | exit=2 traceback=False |
| missing_data | not_applicable | no documented file-input command |
| empty_input | not_applicable | no documented file-input command |
| secret_shaped | not_applicable | no documented file-input command |
| no_network_code | pass | no socket/urllib.request/requests/subprocess/eval imports |
| no_secret_echo | pass | secret-shaped string in output: False |
| dept_no_send | pass | sends/posts are approval-gated drafts; evidence keywords: ['approval', 'never uploads', 'draft', 'gate', 'supplied', 'approval-gated'] |
| gate_flags_in_demo | pass | flags=[('published', 'false'), ('published', 'false'), ('published', 'false'), ('published', 'false'), ('published', 'false'), ('published', 'false')] |

## Limits / gate to real use
- labeled synthetic everywhere.
- Synthetic script: 5 segments, 34 words, est. **15.7s** at 130 wpm
- Queue item taken draft → approved (Erik, synthetic demo) →
- One synthetic thumbnail asset registered
