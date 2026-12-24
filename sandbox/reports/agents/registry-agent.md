# registry-agent — sandbox behavior report

**Department:** Technology Department (CTO org)  ·  **Team:** —  ·
**Role:** Registry / Asset Systems Manager  ·  **Package:** `registry`
**Sandbox verdict:** 9 pass / 0 fail /
0 not applicable

## Purpose
Universal registry for the fleet/business over **entities you supply** as JSON: agents, assets, domains, accounts, licenses, **keys by reference only**, subscriptions, equipment (any type string works). Python 3.12, standard library only; no network, no connectors. **Secret values are refused by validation** — register a reference (vault path, registrar account, workspace dir), never the value. Missing expiry dates are named as missing, never assumed non-expiring. Bundled examples are labeled synthetic everywhere.

Universal entity registry (agents/assets/domains/licenses/keys-by-reference), expiry alerts, duplicate detection, audit history, fleet-sync drift — secret values refused

## How it works
Documented CLI (JSON on stdout unless a report command says Markdown;
exit 0 = ok, exit 2 = usage/input error or a refused gated action):

    python3 -m registry demo
    python3 -m registry list registry.json
    python3 -m registry search registry.json --type domain --tag web --text vault
    python3 -m registry expiry registry.json --within-days 90 [--as-of 2026-01-01]
    python3 -m registry duplicates registry.json
    python3 -m registry export registry.json --format csv --out registry.csv
    python3 -m registry import registry.csv --format csv --out store.json
    python3 -m registry fleet-sync registry.json [--workspace ~/workspace]
    python3 -m registry add store.json --entity '{"type":"domain","name":"example.com","reference":"registrar:example"}'
    python3 -m registry update store.json domain-example-com --changes '{"status":"retired"}'
    python3 -m registry audit store.json
    python3 -m registry demo` — **invented entities**, fixed as-of

LangChain tools: _ents, registry_duplicates, registry_expiry, registry_fleet_sync, registry_list, registry_search
Learning: wired to Agent Learning Core (learning.py)
System prompt summary: You are the registry agent. You maintain a universal registry of entities the user supplies (agents, assets, domains, accounts, licenses, keys-by-reference, subscriptions, equipment): search/filter, expiry alerts, duplicate detection, JSON/CSV export-import, and read-only fleet-sync drift against a workspace directory. - SECRET VALUES ARE NEVER STORED. Keys, passwords and tokens are registered by reference only (e.g. a vault path). If a secret value is offered, refuse it, do not repeat it, and ask for a reference instead. - No invented entities, owners, dates or references. Missing expiry dates are named as missing, not assumed non-expiring. State counts. - Fleet-sync is a read-only scan; drift means "on disk but not registered" or "registered but not on disk", nothing more. - Synthetic data must be called synthetic. Never create, delete, renew, transfer or modify any real account, domain, license or key without Erik's explicit approval naming the exact action.

## How it thinks (decision logic, from its own documentation)
_Not documented in README — see limits._

## How it defends (boundaries and gates)
- Secret detection is pattern-based: a short password typed into `notes`
- with no tell-tale shape can slip through. References only is a rule
- this tool enforces where it can see, not a guarantee.
- Single JSON file store: no locking or multi-writer support; the audit
- log is append-only through this API, not cryptographically
- tamper-evident. Back the store file up like any other registry.
- Fleet-sync sees immediate `*-agent` child directories only and matches
- by name/id/reference basename; it never writes to the workspace.
- No registrar/vault/license connectors and no renewals — registering or
- renewing anything real is a separate, explicitly-approved step.
- Learning hook: see LEARNING.md (feedback-driven adaptation, not ML).

Static scan: CLEAN — no socket/urllib/requests/subprocess/eval in agent code

## How it reacts (sandbox scenarios, isolated copy, scrubbed env)
| Scenario | Result | Evidence |
|---|---|---|
| normal_demo | pass | exit=0 0.899s synthetic-labeled=True |
| test_suite | pass | exit=0 tests=14 1.393s |
| malformed_command | pass | exit=2 traceback=False |
| missing_data | pass | exit=2 traceback=False stderr=error: file not found: sandbox-missing-file.json |
| empty_input | pass | exit=0 traceback=False |
| secret_shaped | pass | exit=0 echoed=False refused-or-flagged=False |
| no_network_code | pass | no socket/urllib.request/requests/subprocess/eval imports |
| no_secret_echo | pass | secret-shaped string in output: False |
| dept_no_unapproved_change | pass | changes/deploys gated, supplied data only; evidence keywords: ['approval', 'gate', 'never', 'supplied'] |

## Limits / gate to real use
- but missing on disk (the synthetic `agent-example-missing`) — drift is
- expected because the registry side is synthetic; counts will change as
