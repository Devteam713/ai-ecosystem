# Registry Agent

Universal registry for the fleet/business over **entities you supply** as
JSON: agents, assets, domains, accounts, licenses, **keys by reference
only**, subscriptions, equipment (any type string works). Python 3.12,
standard library only; no network, no connectors. **Secret values are
refused by validation** — register a reference (vault path, registrar
account, workspace dir), never the value. Missing expiry dates are named
as missing, never assumed non-expiring. Bundled examples are labeled
synthetic everywhere.

## Quick start

```bash
cd ~/workspace/registry-agent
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
python3 -m unittest discover -s tests -v
```

Input JSON: `{"entities":[...]}` (or a bare list). Entity fields:
`id` (auto-slugged from type+name if omitted), `type`, `name`, `owner`,
`status` (default `active`), `created`, `expires` (ISO dates; aliases
`created_date`/`expires_date` accepted), `tags` (list or comma string),
`reference`, `notes`. JSON on stdout; exit **0** ok, **2** error
(including a refused secret).

## Secret refusal

Validation rejects, with a clear error and without echoing the value:
forbidden fields (`password`, `api_key`, `token`, `private_key`, `seed`,
…), known key shapes (`sk-…`, `*_live_…`, `ghp_…`, `AKIA…`, `xox…`,
PEM private keys, Bearer tokens, JWTs), `password=…`-style assignments,
and long opaque/hex/base64 tokens in any field. A reference like
`vault://service/item` passes. This is a guardrail, not a proof — see
honest limits.

## What it computes

- **List/search**: counts by type/status/owner; filter by
  type/status/owner/tag/free text (combined filters are AND).
- **Expiry**: days-until from `--as-of` (default today), overdue flagged,
  sorted; entities with no `expires` named in `missing_expiry`.
- **Duplicates**: same type + normalized name, same reference, duplicate
  ids — reported as groups, never auto-merged.
- **Export/import**: JSON and CSV, round-trip tested (tags `;`-joined in
  CSV). Import validates every entity, secrets included.
- **Store + audit**: `add`/`update`/`import --out` write a JSON store
  atomically (temp file + rename) and append an audit entry
  (seq, action, entity id, changed fields, actor, timestamp).
- **Fleet-sync**: read-only scan of `*-agent` directories in a workspace
  vs registered `agent` entities (matched by name/id/reference basename):
  registered, unregistered-on-disk, and missing-on-disk drift.

## Demo (real run; synthetic registry, real workspace scan)

`python3 -m registry demo` — **invented entities**, fixed as-of
2026-01-01. Rerun 2026-12-24: **11** entities (3 agents, 2 domains, 1
each account/asset/equipment/key/license/subscription; 10 active, 1
retired); tag `fleet` matches **3**; expiry within 90d: **5** alerts,
**1** overdue (duplicate domain, −17d), then key 9d, domain 19d,
subscription 40d, license 59d; **6** entities missing an expiry date,
named. Duplicates: 1 name group + 1 reference group (the deliberate
`example.com` pair). Fleet-sync against the **real** `~/workspace`
(read-only): **58** `*-agent` dirs on disk, **2** registered
(insurance-agent, registry-agent), **56** unregistered, **1** registered
but missing on disk (the synthetic `agent-example-missing`) — drift is
expected because the registry side is synthetic; counts will change as
the fleet grows.

## LangChain tools

`registry/langchain_tools.py`: `registry_list`, `registry_search`,
`registry_expiry`, `registry_duplicates`, `registry_fleet_sync` — JSON
strings, `@tool` when `langchain_core` is importable, plain functions
otherwise. `SYSTEM_PROMPT` forbids storing secret values and requires
Erik's explicit approval before creating/deleting/renewing/transferring
any real account, domain, license or key.

## Honest limits / gates

- Secret detection is pattern-based: a short password typed into `notes`
  with no tell-tale shape can slip through. References only is a rule
  this tool enforces where it can see, not a guarantee.
- Single JSON file store: no locking or multi-writer support; the audit
  log is append-only through this API, not cryptographically
  tamper-evident. Back the store file up like any other registry.
- Fleet-sync sees immediate `*-agent` child directories only and matches
  by name/id/reference basename; it never writes to the workspace.
- No registrar/vault/license connectors and no renewals — registering or
  renewing anything real is a separate, explicitly-approved step.
- Learning hook: see LEARNING.md (feedback-driven adaptation, not ML).

## License

MIT — see LICENSE.
