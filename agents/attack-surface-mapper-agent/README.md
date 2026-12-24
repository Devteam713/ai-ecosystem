# Attack Surface Mapper Agent

Exposure **inventory over asset/domain/cert records you supply**
(JSON/CSV): internet-facing inventory (service, owner), subdomain
takeover-risk flags from supplied records only (dangling-CNAME patterns,
labeled heuristic), certificate expiry flags, a prioritization queue,
diff between two supplied snapshots, and a Markdown report. Coverage is
reported first; every missing field is **unavailable**, never invented.
Python 3.12, standard library only; no database, no connectors, no
network.

## Hard boundary — defensive/authorized-only

This agent is for **Erik's own assets, his registered targets, and
published bug-bounty scope using his own accounts** — detection,
inventory, hardening and reporting. It performs **no DNS resolution, no
scanning or probing, no exploitation, no payloads, no credential
attacks, and no network activity of any kind**; inventory collection
(where authorized) is done by Erik's own tooling, and this agent only
analyzes the exported records. The same boundary is stated in
`SYSTEM_PROMPT.md`, and the design is fail-closed in line with
Sentenial-X: CNAME to an unclaimed-service pattern with no supplied
target status ⇒ "review" (not safe), missing cert expiry ⇒ unavailable
(not valid), unknown exposure ⇒ ranked as internet-facing. Secret-shaped
values in supplied files are refused and never echoed.

The gate to real numbers is explicit: **Erik supplies an asset/domain/
cert record export** (DNS zone export, cloud inventory, cert inventory —
whatever he already has). The bundled example data is labeled synthetic
everywhere it appears; `.example` hosts and documentation IPs are
invented.

## Quick start

```bash
cd ~/workspace/attack-surface-mapper-agent
python3 -m attack_surface demo                       # labeled synthetic sample
python3 -m attack_surface inventory assets.json
python3 -m attack_surface risks     assets.json --as-of 2026-12-24
python3 -m attack_surface queue     assets.csv
python3 -m attack_surface analyze   assets.json
python3 -m attack_surface report    assets.json      # Markdown
python3 -m attack_surface report    assets.json --format json --out r.json
python3 -m attack_surface diff      snapshot-old.json snapshot-new.json
# Odd headers? Map them explicitly (canonical=your_column):
python3 -m attack_surface inventory odd.csv --map asset=hostname
python3 -m unittest discover -s tests -v
```

JSON on stdout except `report` (Markdown by default). Exit codes: **0**
ok (unavailable items are reported in-band, not errors), **2**
usage/input error with a clean `error: ...` on stderr.

## Architecture

```
asset records ─▶ ingest.py     aliases + --map, typed parsing, coverage
(JSON/CSV)       ├─ risks.py   takeover heuristic + cert expiry flags
                 ├─ inventory.py exposure inventory + priority scoring
                 ├─ diff.py    snapshot diff with exposure-flip callouts
                 └─ report.py  analyze() assembly + Markdown rendering
cli.py            argparse subcommands, exit-code contract
langchain_tools.py  4 tools over the same modules (plain functions if
                    langchain_core is absent) + SYSTEM_PROMPT
learning.py / LEARNING.md  Agent Learning Core feedback hook
```

## Intake schema

Canonical fields: `asset, record_type, target, service, owner,
internet_facing, port, protocol, cert_expiry, cert_issuer,
target_status, resolves, status, first_seen, last_seen, environment`.
Auto-detection matches common export aliases (`hostname/domain` → asset,
`points_to/cname_target` → target, `public/external/exposure` →
internet_facing, `ssl_expiry/not_after` → cert_expiry, …; full table in
`ingest.ALIASES`). Headers are normalized (case/space/hyphen
insensitive), CSV `#` comment lines are skipped (a `# SYNTHETIC` comment
labels the dataset synthetic in every output), delimiters are sniffed.
JSON accepts a list of objects or
`{"assets"|"records"|"domains"|"results"|"data"|"inventory": [...]}`.

Normalization rules, stated plainly:

- `internet_facing` accepts booleans and `yes/no`, `public/internal`,
  `external/private`, `exposed/isolated`-style values; anything else is
  unavailable (raw value kept), never guessed — and unavailable exposure
  ranks as internet-facing, fail-closed.
- Rows with no asset are **unkeyable**: counted and excluded, never
  silently dropped or merged.
- Dates parse from ISO and common export formats; unparseable ⇒
  unavailable.

## Takeover heuristic, certs, priority, diff — definitions and limits

- **Takeover risk** (heuristic, supplied fields only): a supplied CNAME
  record whose target matches a known unclaimed-service suffix pattern
  (GitHub/GitLab Pages, Heroku, S3/CloudFront/Elastic Beanstalk, Azure
  App Service/CloudApp/Traffic Manager/CDN, Shopify, Bitbucket, Netlify,
  Vercel, Surge, Pantheon, WP Engine, Read the Docs, Fastly, Ghost,
  Zendesk, UserVoice, Freshdesk — full list in `risks.TAKEOVER_PATTERNS`).
  Level **possible** when the supplied record itself says the target is
  dangling (`target_status` in dangling/unclaimed/nxdomain/not_found/…
  or `resolves: false`); level **review** when the record says nothing
  about target status (unavailable — claimed vs dangling cannot be told
  apart from the file); **no flag** when the record says claimed/active.
  This agent performs no DNS or HTTP check, so no flag is ever a
  confirmed takeover or confirmed unclaimed resource — verification and
  remediation (remove/reclaim the record) are the operator's authorized
  steps.
- **Cert expiry**: from the supplied `cert_expiry` only, as of
  `--as-of` (default today): expired / ≤14 days / ≤30 days / ok /
  unavailable. It does not validate chains, names, or revocation.
- **Priority** (0–100, capped): exposure internet-or-unknown 40 /
  internal 15 / isolated 5, + takeover possible 30 / review 15, + cert
  expired 20 / ≤14d 15 / ≤30d 8 / unavailable 5, + sensitive
  service/port 10 (admin/vpn/rdp/ssh/db-like names; ports
  22/23/3389/3306/5432/27017/6379/9200/5900), + ownerless 5. Every point
  is listed in the row's basis. Triage ordering, **not** a risk
  quantification (no asset value, no threat model).
- **Diff**: keyed by `(asset, record_type)`; added / removed / changed
  with per-field old→new, and callouts for assets that became
  internet-facing and CNAME target changes. It compares two supplied
  files; it cannot tell which snapshot is correct.

## Honest limits

- Analysis of supplied records only. It cannot discover assets, confirm
  a record still exists, confirm a takeover, or validate a certificate —
  that is the authorized inventory tooling's and operator's job. Stale
  exports produce stale inventories; coverage and unavailable counts
  surface that, they don't fix it.
- The takeover pattern list is a heuristic subset; absence of a flag is
  not proof a CNAME is safe.
- No ticketing, notifications, persistence, or multi-user workflow:
  files in, JSON/Markdown out. It writes only where `report --out`
  points.

## Learning

Wired to the Agent Learning Core pattern: see `LEARNING.md`.
`python3 learning.py "<task>" success|fail|partial [feedback -1..1]`
records outcomes (feedback-driven adaptation, not ML training).

MIT licensed. Original code, no vendor branding, no secrets.
