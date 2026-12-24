# Enterprise Data Agent

Vendor-neutral, file-based data catalog + profiling + quality + lineage +
PII-shape detection + safe query + audit log for Erik's datasets. Original
code and copy, no vendor branding or dependency. Python 3.12, standard
library only (`csv`, `json`, `sqlite3`, `re`, `fcntl`) — no warehouse, no
server, no network. Datasets are local CSV / JSON / SQLite files; anything
beyond that is a named gate (below), never faked.

## Quick start

```bash
cd ~/workspace/enterprise-data-agent
python3 -m edata demo                       # labeled sample data, real numbers
python3 -m edata --catalog catalog/catalog.json --actor erik \
  register sample_customers examples/sample_customers.csv \
  --owner erik --tag sample --access internal
python3 -m edata list
python3 -m edata profile sample_customers
python3 -m edata quality sample_customers --key customer_id \
  --rules-file examples/sample_rules.json --sla-hours 8760   # exit 1: checks fail
python3 -m edata lineage add sample_customers --transform clean_and_mask \
  --output customers_clean
python3 -m edata lineage show customers_clean
python3 -m edata query sample_customers --where "status = active" \
  --where "age >= 40" --columns customer_id,age --mask-pii --format table
python3 -m edata audit --limit 20
python3 -m unittest discover -s tests -v    # 15 tests
```

Global flags (`--catalog`, `--actor`, `--audit`) come before the subcommand.
Output is JSON on stdout except `query --format table`. Exit codes:
**0** ok, **1** quality checks failed, **2** usage/input error (clean
`error: ...` on stderr, no traceback).

## Architecture

```
 human / agent ──▶ cli.py (argparse, exit 0/1/2)
                     ├─ catalog.py  datasets + lineage, flock + atomic JSON
                     ├─ readers.py  CSV / JSON / SQLite (read-only)
                     ├─ profile.py  type inference + column stats
                     ├─ pii.py      email/phone/SSN/card shapes, masking
                     ├─ quality.py  completeness/dupes/rules/freshness/score
                     ├─ query.py    allowlisted filters, bound parameters
                     └─ audit.py    append-only JSONL, no raw values
 langchain_tools.py ── 4 tools over the same modules (plain functions if
                       langchain_core is absent) + SYSTEM_PROMPT.md
 demo.py ──────────── labeled-sample end-to-end run, numbers computed live
```

| Module | Lines | Responsibility |
|---|---|---|
| `edata/cli.py` | 194 | CLI, exit-code contract, audit wiring |
| `edata/catalog.py` | 169 | Catalog + lineage store: locking, atomic writes, access gate |
| `edata/quality.py` | 155 | Quality checks, user rules, freshness, 0–100 score |
| `edata/query.py` | 146 | Safe filter query (files in memory, SQLite parameterized) |
| `edata/profile.py` | 110 | Schema inference, nulls/uniqueness/numeric stats/top values |
| `edata/demo.py` | 106 | Sample-data demo |
| `edata/readers.py` | 106 | CSV/JSON/SQLite readers, format detection |
| `edata/pii.py` | 103 | PII-shape patterns, Luhn check, masking |
| `edata/langchain_tools.py` | 98 | 4 LangChain tools + system prompt |
| `edata/audit.py` | 48 | Append-only audit JSONL |

## Catalog

One JSON file (default `catalog/catalog.json`, schema v1):

```json
{"schema_version": 1, "version": 3, "created": "...",
 "datasets": {"sample_customers": {
   "name": "sample_customers", "path": "/abs/path/sample_customers.csv",
   "format": "csv", "table": null, "owner": "erik", "tags": ["sample"],
   "access_policy": "internal", "description": "", "registered_at": "..."}},
 "lineage": [{"source": "...", "transform": "...", "output": "...",
              "note": "", "recorded_at": "..."}]}
```

- Register validates the name (`[A-Za-z0-9_.-]+`), that the file exists, the
  format (`csv|json|sqlite`, inferred from extension or `--format`), and the
  access policy (`public|internal|restricted`). Re-registering a name is
  refused unless `--replace`. Paths are stored resolved/absolute.
- Writes take an exclusive `fcntl.flock` on `<catalog>.lock`, reload under
  the lock (concurrent writers merge instead of clobbering), then write via
  temp file + `fsync` + `os.replace` — a crash leaves the old or new
  catalog, never a torn one. `version` increments per write.
- **Access policy is a local gate, not authentication.** A `restricted`
  dataset is readable only when `--actor` equals its registered owner;
  anyone who can edit the catalog file or pass `--actor <owner>` bypasses
  it. It prevents accidental agent access, nothing more.

## Readers

- **CSV**: header row required; empty cells count as null.
- **JSON**: a list of objects, or `{"rows": [...]}`; columns are the union
  of keys in first-seen order; missing keys are null.
- **SQLite**: opened read-only (`mode=ro`); `--table` selects the table
  (default: first user table). Table names are allowlisted against
  `sqlite_master`, never interpolated from user input unchecked.
- Everything loads into memory. Right-sized for files an agent can profile
  interactively, not for multi-GB extracts (see limits).

## Profiling

Per column: inferred type (`integer|number|boolean|date|string|empty` —
all non-null values must parse as that type), non-null count, null count and
%, distinct count, uniqueness ratio, `min/max/mean` for numeric columns,
`min/max` for dates, and top-5 values for columns with ≤50 distinct values.
Top values are PII-masked (below), so a profile report is safe to paste
into an agent context.

## PII detection (shapes, masked)

Shape-based flagging per column, with counts, rows flagged, and up to 3
**masked** samples per type. Raw values never appear in profile, quality,
demo, or audit output — tests assert the planted raw values are absent.

| Type | Shape | Masked sample |
|---|---|---|
| email | `local@domain.tld` | `a***@example.com` |
| phone | optional `+cc`, `(555) 010-1001` / `555-010-1001` style separators required (plain numeric ids don't flag) | `***-***-1001` |
| ssn | `ddd-dd-dddd` | `***-**-6789` |
| card | 13–19 digits (spaces/dashes ok) **and** Luhn-valid | `**** **** **** 1111` |

A match means "looks like", not "verified personal data": SSN-shaped order
numbers flag, and obfuscated PII (`ada at example dot com`) does not. Names
and addresses are not detected — there is no reliable shape for them.

## Data quality

Checks, each `{name, status: pass|fail|skipped, score 0–1, detail}` with
counts only (never raw offending values):

- **completeness** — 1 − null cells / total cells, with nulls per column;
  passes at `--min-completeness` (default 0.95).
- **duplicates_exact** — exact duplicate rows.
- **duplicates_key:<col>** — with `--key`: duplicate + null key values.
- **User rules** (`--rule '<json>'` repeatable, or `--rules-file`):
  `range` (`min`/`max`, non-numeric values counted separately), `format`
  (regex), `allowed_values`, `not_null`, `unique`. Unknown column/type or a
  bad regex is a clean error, not a silent skip.
- **freshness** — file mtime age vs `--sla-hours`. With no SLA it is
  reported as `skipped` and excluded from the score rather than passed.

`quality_score` is the unweighted mean of scored checks × 100. The CLI
exits 1 when any check fails, so it can gate a pipeline step.

## Lineage

`lineage add SOURCE --transform NAME --output OUTPUT [--note ...]` records
a source → transform → output edge (nodes may be registered datasets or
external names). `lineage show NAME` returns transitive `upstream` and
`downstream` node lists (BFS, cycle-safe) plus the direct edges touching
the node.

## Query (no raw SQL)

`query NAME --where "column op value"` (repeatable, ANDed),
`--columns a,b`, `--limit N` (1–10000, default 100), `--order-by col
[--desc]`, `--format json|table`, `--mask-pii`.

- Operators are allowlisted: `= != < <= > >= contains startswith`.
- Columns (filter, select, order-by) are allowlisted against the dataset
  schema; anything else is a clean error.
- SQLite: values are **bound parameters**; identifiers come only from the
  allowlist and are quoted. CSV/JSON: literal in-memory comparison, numeric
  when both sides parse as numbers, string otherwise; nulls match only `!=`.
- A filter value like `x' OR '1'='1` is a literal string that matches
  nothing — covered by tests on both the file and SQLite paths.
- `--mask-pii` masks PII-shaped values in returned rows. The LangChain
  query tool always masks. Plain CLI query without the flag returns the
  owner's own data as-is; that is a deliberate local-owner choice, and the
  access is audit-logged either way.

## Audit log

Append-only JSONL at `<catalog>.audit.jsonl` (override `--audit`), one
event per catalog/profile/quality/lineage/query access:
`{at (UTC ISO), actor, action, dataset, detail}`. Appends are flocked and
fsynced. Details carry counts, scores, and filter **columns/operators
only — never filter values or row data**. Corrupt lines are skipped on
read, never fatal. `audit --limit N` prints the most recent events.

## LangChain tools

`edata/langchain_tools.py` exposes `catalog_list`, `profile_dataset`,
`quality_report`, `query_dataset` over the same modules, reading
`EDATA_CATALOG` (default `catalog/catalog.json`) and `EDATA_ACTOR`
(default `agent`, so restricted datasets stay denied unless the actor is
the owner). Wrapped with `@tool` when `langchain_core` is importable,
plain JSON-returning functions otherwise. `SYSTEM_PROMPT` (also
`SYSTEM_PROMPT.md`): start from the catalog, cite quality scores and
failing checks, flag PII with counts and **never output raw PII**, query
only through the filter tool, check lineage before changes, name the
connector gate instead of inventing one, never present sample data as real.

## Examples (sample data only)

`examples/` is invented, labeled sample data — see `examples/README.md`.
`sample_customers.csv` (10 rows) has planted PII shapes (example.com
emails, 555-010-xxxx phones, SSN-shaped strings, test card
4111-1111-1111-1111) and planted quality issues (exact duplicate row,
duplicate key, nulls, ages −5/999, a bogus status, a malformed email).
`sample_orders.json` (6 rows) and `sample_inventory.csv` (5 rows) are
clean. `sample_rules.json` holds the customer quality rules.

## Demo (real run, labeled sample)

`python3 -m edata demo` registers the three sample files plus a temp
SQLite copy of the orders in a temp catalog, adds lineage edges, profiles
and quality-checks the customers, queries SQLite, and returns masked rows.
Rerun 2026-12-24:

- 4 datasets registered; customers: **10 rows × 8 columns**
- Age: integer, 1 null, min −5, max 999, mean 251.0 (planted outliers)
- PII flagged: **email 8, phone 8, ssn_shape 3, card_shape 2**
- Quality: **score 84.05, passed: false** — completeness 20/80 null cells,
  1 exact duplicate, 1 duplicate key, 3 age-range violations,
  2 allowed-values violations, 1 email-format violation, freshness pass
- Lineage: `customer_orders` upstream = customers_clean, sample_orders,
  sample_customers
- SQLite query `amount >= 100`: **3 orders** (O1003, O1005, O1001)
- Masked sample row: `a***@example.com`, `***-**-6789` — no raw PII
- 9 audit events recorded during the run

## Testing

15 tests, `python3 -m unittest discover -s tests`, stdlib `unittest`,
temp dirs only: catalog register/persist/duplicate-refusal, restricted
policy gate, profile types/stats/top values, PII flags + raw-value absence
in reports, PII units (incl. Luhn rejection), quality rules/score,
freshness SLA + clean-dataset 100.0, lineage both directions, CSV query
filters/select/limit/masking, injection-as-literal + column allowlist,
parameterized SQLite query, JSON dataset + audit log, full CLI end-to-end
(incl. exit codes 0/1/2 and audit action sequence), demo numbers + no raw
PII, LangChain tools as plain functions with masking.

## Honest limits and gates

- **File-based only.** Enterprise warehouses (Snowflake/BigQuery/Redshift),
  SaaS connectors, and live databases are **Erik's credentials + setup**
  gate: this agent does not connect to them, and no connector is simulated.
  Export a CSV/JSON/SQLite snapshot and register that.
- In-memory readers: profiling a file means loading it. Fine for
  agent-scale files; not a streaming/big-data engine.
- PII detection is shape-only (see above): false positives on lookalike
  ids, false negatives on names/addresses/obfuscation. It is a flagging
  aid, not a compliance certification.
- Access policy and audit actor are local conventions, not authentication
  or tamper-proof logging; anyone with filesystem access can edit both.
- Quality score is an unweighted mean — a freshness failure and a
  completeness failure count equally unless you gate on individual checks.
- Freshness uses file mtime, which copies/exports reset; it says when the
  file landed, not when the underlying data was produced.
- Single-file JSON catalog with locking: safe for occasional concurrent
  writers, not a high-throughput multi-writer catalog service.
- No transforms are executed: lineage records edges, it does not run
  pipelines or materialize outputs.

## License

MIT — see LICENSE.
