# Identity & Access Agent

Defensive account-hygiene audits over account **references** you supply
(CSV/JSON exports or a local register): MFA coverage, privileged access
review cycles, dormant accounts, orphaned/shared account flags, and
access recertification campaigns with approve/revoke tracking. Coverage
is reported first and every missing field is marked **unavailable**,
never invented. Python 3.12, standard library only; no database, no
connectors, no network. Original code, no vendor branding.

## Hard boundary — defensive / authorized only

- **Account references only.** This agent never accepts, stores, or
  echoes passwords, tokens, API keys, private keys, seeds, OTPs, or any
  other secret/credential value. Input is scanned before use
  (`identityaccess/secrets_guard.py`): credential-named fields
  (`password`, `api_key`, `token`, `private_key`, `seed`, …) and
  secret-shaped values (PEM private keys, AWS/GitHub/OpenAI/Slack key
  shapes, JWTs, bearer tokens, `0x`+64-hex keys, credential assignments,
  URL-embedded credentials, long high-entropy tokens) are **refused
  outright** — the whole file/register entry is rejected and the error
  names only the field, row, and pattern kind, never the value. If a
  real secret was supplied, remove it from the export and rotate it;
  it was not stored here.
- **No identity-provider connection.** Nothing logs in, tests
  credentials, or changes access. Recertification approve/revoke entries
  are tracking records; an authorized admin executes decisions in the
  real system.
- **Authorized data only.** Run this on systems/accounts you own or are
  authorized to audit. Flags are prompts to verify with the owner, not
  proof of compromise.
- The gate to real numbers is explicit: **Erik supplies a CSV/JSON
  export** (from an IdP, cloud console, spreadsheet, wherever) with
  references only. The bundled example data is labeled synthetic
  everywhere it appears.

## Quick start

```bash
cd ~/workspace/identity-access-agent
python3 -m identityaccess demo                                  # labeled synthetic sample
python3 -m identityaccess audit      path/to/accounts.csv        # everything, JSON
python3 -m identityaccess mfa        path/to/accounts.csv
python3 -m identityaccess dormant    path/to/accounts.csv --days 90 --as-of 2026-12-24
python3 -m identityaccess privileged path/to/accounts.csv --interval-days 90
python3 -m identityaccess orphans    path/to/accounts.csv
python3 -m identityaccess report     path/to/accounts.csv        # Markdown
python3 -m identityaccess report     path/to/accounts.csv --format json --out report.json
# Odd headers? Map them explicitly (canonical=your_column):
python3 -m identityaccess mfa odd.csv --map mfa_enabled=has_2fa,account_id=principal

# Persistent register (references only) + recertification campaign:
python3 -m identityaccess register add --register register.json \
  --account-id acct-001 --system IdP --owner alice.example \
  --privileged true --mfa-enabled true --reviewer ciso.example
python3 -m identityaccess register list --register register.json --privileged-only
python3 -m identityaccess campaign create --register register.json \
  --name "Q4 privileged review" --scope privileged --due 2026-12-31
python3 -m identityaccess campaign decide --register register.json \
  --campaign "Q4 privileged review" --account acct-001 \
  --decision approve --by ciso.example
python3 -m identityaccess campaign status --register register.json \
  --campaign "Q4 privileged review"

python3 -m unittest discover -s tests -v                        # 19 tests
```

JSON on stdout except `report` (Markdown by default). Exit codes: **0**
ok (unavailable checks are reported in-band, not errors), **2**
usage/input error with a clean `error: ...` on stderr — including
secret-shaped input, refused without echoing the value.

## Architecture

```
CSV/JSON export ─▶ secrets_guard.py  refuse credential fields/shapes,
                                     never echo the value
                   ingest.py         schema mapping (aliases + --map),
                                     typed parsing, coverage report
                   audit.py          MFA coverage, privileged review
                                     cycles, dormancy, orphaned/shared
                   report.py         audit_all() + Markdown rendering
register.py        persistent register JSON + recertification campaigns
                   (approve/revoke tracking, completion, revoke list)
cli.py             argparse subcommands, exit-code contract
langchain_tools.py 4 tools over the same modules (plain functions if
                   langchain_core is absent) + SYSTEM_PROMPT
learning.py        fleet feedback hook (secret-shaped notes refused)
```

Design invariant: **coverage before conclusions.** A check whose input
field is absent returns `{"available": false, "reason": "..."}` — the
agent is instructed (SYSTEM_PROMPT.md) to quote that reason, not fill
the gap. Blank values in a present field are distinct from a missing
field: blank `last_login` = never-logged-in flag, blank `last_review`
on a privileged account = never-reviewed flag, blank `mfa_enabled` =
unknown (excluded from coverage %, counted separately).

## Schema mapping

Canonical fields: `account_id, username, system, owner, owner_status,
account_type, privileged, shared, mfa_enabled, mfa_method, last_login,
created_at, status, reviewer, last_review`. Auto-detection matches
common aliases (`app/application` → `system`, `2fa_enabled/mfa` →
`mfa_enabled`, `is_admin` → `privileged`, `last_sign_in` → `last_login`,
`manager/certifier` → `reviewer`; full table in `ingest.ALIASES`).
Headers are normalized (case/space/hyphen-insensitive), CSV comment
lines starting with `#` are skipped (a `# SYNTHETIC` comment labels the
dataset as sample data in every output), delimiters are sniffed, dates
parse ISO plus common `MM/DD/YYYY`-style formats, booleans parse
true/false/yes/no/enabled/disabled (anything else = unknown, never
guessed). JSON accepts a list of objects or
`{"records"|"data"|"rows"|"accounts": [...]}`. `--map field=column,...`
overrides detection; unknown fields/columns are clean errors naming the
actual columns. There is deliberately **no canonical field for any
credential** — a password/token column can only trigger refusal.

## Audit definitions (and their limits)

| Check | Definition | Needs |
|---|---|---|
| MFA coverage | enabled / known-state, active accounts; overall, privileged vs not, by system; gaps listed privileged-first | mfa_enabled (privileged/system splits need those fields) |
| Privileged review cycle | next due = last_review + interval (default 90d); overdue / due ≤30d / current / never reviewed | privileged + last_review |
| Dormant | active, age = as_of − last_login ≥ threshold (default 90d); 90–179/180–364/365+ buckets; never-logged-in, unparseable, future-dated flagged separately | last_login |
| Orphaned | no owner recorded, owner unknown/unassigned, or owner_status departed/terminated/offboarded | owner and/or owner_status |
| Shared | explicit shared flag or account_type shared/group/team; generic usernames (admin/root/…) listed separately as *possible*, verify-don't-assume | shared/account_type/username |

Inactive accounts (status disabled/inactive/suspended/deleted) are
excluded from active-account audits and counted in the summary.
Duplicate account references within a system are flagged in the summary.

## Recertification campaigns

Campaigns live in the register file: `create` snapshots matching
register accounts (scope `all`, `privileged`, or `system:<name>`) as
pending items with a due date; `decide` records approve/revoke with
reviewer, date, and optional note (all secret-scanned); `status`
reports pending/approved/revoke counts, completion %, overdue state,
pending accounts, and the revoke list for an authorized admin to
execute in the real system. This agent never executes the revocation.

## LangChain tools

`identityaccess/langchain_tools.py`: `audit_access(path, as_of="",
dormant_days=90)`, `mfa_coverage(path)`, `dormant_accounts(path,
as_of="", threshold_days=90)`, `access_report(path, as_of="")` — JSON
strings, wrapped with `@tool` when `langchain_core` is importable, plain
functions otherwise. Secret-shaped input returns a value-free error.
`SYSTEM_PROMPT` (also `SYSTEM_PROMPT.md`) states the hard boundary,
requires citing coverage/missing fields, and requires calling synthetic
data synthetic every time its numbers are quoted.

## Demo (real run on labeled synthetic data)

`python3 -m identityaccess demo` runs the full audit on
`examples/synthetic_accounts.csv` — **generated sample data, not real
accounts** (see `examples/README.md`), as-of 2026-12-24. Rerun
2026-12-24:

- 24 accounts (23 active, 1 disabled), 15/15 canonical fields mapped,
  7 privileged active; systems: IdP 6, Cloud Console 5, CRM 5,
  Data Warehouse 4, VPN 3 (active)
- MFA coverage **63.64%** overall (14/22 known, 1 unknown);
  privileged **57.14%** (4/7); 8 accounts without MFA, privileged
  acct-005/acct-013/acct-019 first
- Privileged review (90d interval): 3 overdue (acct-019 due 2026-08-13,
  acct-005 due 2026-11-18, acct-006 due 2026-11-30), 1 never reviewed
  (acct-013), 3 current
- Dormant (≥90d): **7** accounts (2 privileged), buckets 90–179: 2,
  180–364: 4, 365+: 1 (acct-011, 417d); 1 never logged in (acct-018)
- Orphaned: **4** (acct-007/acct-017 owner departed, acct-011 no owner,
  acct-024 owner unknown); shared: **2** (acct-012, acct-013)

Sample-data artifacts, quoted only to show the math runs.

## Testing

19 tests, `python3 -m unittest discover -s tests`, stdlib `unittest`:
synthetic ingest + alias/JSON mapping, credential-field refusal and
seven secret shapes refused with the value absent from the error,
secret in any cell refusing the whole file, normal references
(UUID/email/id) not flagged, MFA math + privileged-first gaps +
missing-field unavailability, dormancy thresholds/never-logged-in,
privileged overdue/never-reviewed + missing-field unavailability,
orphaned/shared flags, register add/duplicate/secret refusal +
persistence, campaign lifecycle (create/decide/status/revoke list),
Markdown report boundary + synthetic label, CLI demo + secret exit
code 2 without echo + register/campaign flow, LangChain tools as plain
functions.

## Honest limits / gates

- **Real data gate:** Erik supplies the export (references only) or
  builds the register. No IdP/cloud/directory connectors are built or
  claimed; adding one is a separate, explicitly-approved step.
- The secrets guard is shape-based defense-in-depth, not a guarantee:
  a weak human password in a free-text field may not match a known
  shape. Keep credentials out of exports at the source; rotate anything
  that was ever exported.
- Audit quality is bounded by the export: owner accuracy, MFA state,
  and last-login semantics (interactive vs token refresh) are the
  source system's, reported as-is.
- Single-file, in-memory analysis and a JSON register: right-sized for
  hundreds-to-thousands of accounts, not an enterprise IGA platform.

## License

MIT — see LICENSE.
