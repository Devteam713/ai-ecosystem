# Data Engineer Agent

Pipeline register, ETL job definitions + run log, schema change
tracker, data freshness SLA checks and a transform catalog — over a
JSON register **you supply**. Python 3.12, standard library only; no
database driver, no connectors, no network. Original code, no vendor
branding.

**Definitions and logs only.** Nothing here connects to a database,
runs a job, polls a scheduler, or claims live state. Sources,
destinations and timestamps are names/values from your register,
reported as supplied. The gate to real records is explicit: **Erik
supplies the register JSON** (exported or hand-maintained); the bundled
example is labeled synthetic everywhere it appears. Missing sections
and fields are marked **unavailable**, never invented.

## Quick start

```bash
cd ~/workspace/data-engineer-agent
python3 -m dataeng demo                              # labeled synthetic sample
python3 -m dataeng analyze    register.json          # coverage + all sections
python3 -m dataeng pipelines  register.json
python3 -m dataeng jobs       register.json
python3 -m dataeng runs       register.json [--job load_orders]
python3 -m dataeng schema     register.json [--table warehouse.fact_events]
python3 -m dataeng freshness  register.json [--now 2026-12-24T09:00:00Z]
python3 -m dataeng transforms register.json
python3 -m dataeng report     register.json          # Markdown (--format json, --out f)
python3 -m unittest discover -s tests -v             # 16 tests
```

JSON on stdout except `report` (Markdown by default). Exit codes: **0**
ok (unavailable sections are reported in-band, not errors), **2**
usage/input error with a clean `error: ...` on stderr.

## Register format

All sections optional; absent/empty → that section reports
`{"available": false, "value": null, "reason": "..."}`.

```json
{
  "label": "optional; containing 'synthetic' labels the data synthetic",
  "as_of": "2026-12-24T09:00:00Z",
  "pipelines":      [{"name","owner","source","destination","schedule","description"}],
  "jobs":           [{"name","pipeline","source","destination","schedule","transforms":[names]}],
  "runs":           [{"job","status":"success|fail","started_at","duration_s","rows_in","rows_out","error"}],
  "schema_changes": [{"table","change_type","column","detail","at","by","breaking":true}],
  "freshness":      [{"dataset","last_updated","sla_hours"}],
  "transforms":     [{"name","kind","description","inputs","outputs","owner"}]
}
```

Credentials never belong in the register — reference them by name only
(e.g. `"credential_ref": "env:DATABASE_URL"` as a name, no value).
Secret-shaped input (connection string with password, `api_key` /
`password` fields, private keys, seed phrases, `sk-`/`ghp_`/AWS keys)
is **refused before parsing and never echoed** (exit 2).

## What each section computes

- **Pipelines** — register rows with their jobs attached, incomplete
  records (missing name/owner/source/destination) flagged, jobs
  referencing an unknown pipeline listed.
- **Jobs** — ETL definitions; transforms a job claims that are absent
  from the catalog are flagged.
- **Runs** — overall + per-job success/fail counts, success rate
  (unknown statuses like `running` excluded from the denominator and
  counted separately), avg/max duration, total rows in/out, latest run
  per job, failure list with supplied error text. Missing
  duration/row fields are counted (`duration_records`,
  `row_count_records`), not filled in.
- **Schema changes** — by table/type counts and a chronological log.
  Breaking-ness: explicit `"breaking"` boolean wins; otherwise inferred
  only for known types (`drop_column`, `rename_column`,
  `add_not_null_column`, … = breaking; `add_column`, `add_index`, … =
  not) and labeled `inferred_from_change_type`. Unknown change types
  report `breaking: null` — unknown is not safe.
- **Freshness** — age = clock − `last_updated`, breach when age >
  `sla_hours`, with `over_by_hours`. Clock basis is always stated:
  `--now` if given, else the register's `as_of`, else current UTC.
  Missing `last_updated`/`sla_hours` → `unavailable`, never "fresh".
  Future timestamps are flagged, not hidden.
- **Transforms** — catalog by kind, `used_by_jobs` cross-check, unused
  catalog entries, and used-but-uncatalogued transforms.

## Architecture

```
register.json ─▶ registry.py   load/validate, coverage, synthetic label
                 ├─ pipelines.py   pipeline register + job definitions
                 ├─ runs.py        run-log stats
                 ├─ schema.py      schema change tracker
                 ├─ freshness.py   SLA breach checks (explicit clock)
                 ├─ transforms.py  transform catalog cross-check
                 ├─ report.py      analyze() assembly + Markdown
                 └─ safety.py      secret-shape refusal (un-echoed)
cli.py            argparse subcommands, exit-code contract
langchain_tools.py  6 tools over the same modules (plain functions if
                    langchain_core is absent) + SYSTEM_PROMPT
learning.py / LEARNING.md   fleet feedback hook (Agent Learning Core)
```

## LangChain tools

`dataeng/langchain_tools.py`: `analyze_register(path)`,
`pipeline_summary(path)`, `run_log_summary(path, job="")`,
`freshness_sla_check(path, now="")`, `schema_change_log(path, table="")`,
`transform_catalog_summary(path)` — JSON strings, wrapped with `@tool`
when `langchain_core` is importable, plain functions otherwise.
`SYSTEM_PROMPT` (also `SYSTEM_PROMPT.md`) requires citing coverage,
never claiming live DB state, stating the freshness clock basis, and
calling synthetic data synthetic every time its numbers are quoted.

## Demo (real run on labeled synthetic data)

`python3 -m dataeng demo` runs on `examples/synthetic_register.json` —
**generated sample data, not Erik's or any real system's records**
(see `examples/README.md`). Run 2026-12-24:

- 3 pipelines, 3 jobs, 7 runs, 4 schema changes, 4 freshness datasets,
  5 transforms; `events_stream` flagged incomplete (missing owner)
- Runs: 5 success / 1 fail / 1 unknown (`running`) → **83.33%** success
  rate; avg duration 405.83s over 6 records; 212,900 rows in /
  212,670 out; `load_orders` 66.67% with the sample failure listed
- Schema: 2 breaking (1 explicit, 1 inferred `drop_column`),
  1 non-breaking, 1 unknown (`partition_change`)
- Freshness at register `as_of` 2026-12-24T09:00Z: **1 breach**
  (`warehouse.dim_customers`, age 54.75h vs 26h SLA, 28.75h over),
  2 within SLA, 1 unavailable (missing `last_updated`)
- Transforms: `unused_cleanup` unused; `mystery_transform` used by a
  job but not in the catalog

## Testing

16 tests, `python3 -m unittest discover -s tests`, stdlib `unittest`:
coverage + synthetic labeling, missing-section unavailability (never
invented), bad-shape clean errors, pipeline/job/orphan cross-checks,
unknown + unused transforms, run-stat math on hand-checked fixtures
(success rate excludes unknown status), job filter, breaking inference
+ unknown, freshness breach/over-by/unavailable + explicit clock,
secret refusal un-echoed (connection string + secret field name),
every CLI subcommand + exit codes, demo numbers, Markdown synthetic
label, LangChain tools as plain functions.

## Honest limits / gates

- **No live anything:** no DB connections, no job execution, no
  scheduler/API polling, no schema introspection. If a register says a
  pipeline exists or a dataset updated at T, that is the register's
  claim, reported as supplied — wiring a real source system is a
  separate, explicitly-approved step with its own credentials.
- Freshness quality is bounded by the `last_updated` values supplied;
  a stale register produces stale verdicts (the clock basis is stated
  so this is visible).
- Breaking-ness inference covers a small known-type table; anything
  else is `unknown`, by design.
- Single-file, in-memory: right-sized for hand/exported registers, not
  a metadata platform (no lineage graph, no alerting, no persistence
  beyond the file you keep).

## License

MIT — see LICENSE.
