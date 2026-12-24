# Database Admin Agent

Schema register, backup schedule + restore-test checklist records,
**supplied** query-log analysis (slow-query ranking), and capacity/growth
tracking from supplied stats snapshots. Python 3.12, standard library only.

**Safety invariant: NO database connections, no credentials, no infra
changes.** This agent never runs queries, backups, restores, or migrations.
Schedules/checklists record operator-reported state. Missing data is
**unavailable**, never invented. The bundled example is labeled synthetic.

## Quick start

```bash
cd ~/workspace/database-admin-agent
python3 -m dbadmin demo
python3 -m dbadmin add schema --name orders --engine postgres --owner erik --tables 14
python3 -m dbadmin add backup --schema orders --interval-days 1 --last-backup 2026-12-23 --location-ref vault-ref:orders-backups
python3 -m dbadmin add stat --schema orders --date 2026-12-24 --size-gb 46
python3 -m dbadmin schedule --today 2026-12-24
python3 -m dbadmin restore --schema orders --pass backup_located,restore_to_isolated_target,integrity_check,row_count_spot_check --tester erik
python3 -m dbadmin slowlog query_log.csv --top 10
python3 -m dbadmin capacity --schema orders --capacity-gb 100
python3 -m dbadmin list
python3 -m unittest discover -s tests -v   # 11 tests
# Store commands accept --store path (default dbadmin-store.json)
```

JSON on stdout. Exit **0** ok, **2** input error (incl. secret-shaped
input, refused un-echoed). Backup locations are references only.

## Features and limits

- **Schema register**: name/engine/owner/tables; duplicates refused.
- **Backup schedule**: next due = last recorded backup + interval;
  overdue/due-today/scheduled. No last backup recorded = unknown, not assumed.
- **Restore-test checklist**: 6 steps, 4 required; PASS only when all
  required steps are operator-reported pass and none failed. Records only.
- **Slow queries**: supplied CSV `query,duration_ms[,calls]`; ranked by
  total time (avg × calls), with avg/max. No database is queried; query
  text is stored as supplied — scrub literals before exporting if sensitive.
- **Capacity**: growth/day from ≥2 snapshots; days-to-capacity is a
  **labeled linear extrapolation**, not a forecast. <2 snapshots, no
  capacity, or non-growing = unavailable with reason.

## LangChain tools

`dbadmin/langchain_tools.py`: `backup_status`, `slow_queries`,
`capacity_report` — JSON strings, `@tool`-wrapped when available.
`SYSTEM_PROMPT` forbids connections/execution and requires honest labeling.

## Demo (real run on labeled synthetic data)

`python3 -m dbadmin demo` — **generated sample data, not any real
database's records** (as-of 2026-12-24):

- Backups: BAK-1 (orders, daily) due today; BAK-2 (analytics, weekly)
  **overdue** (last 2026-12-10)
- Restore test RST-1: PASS (4 required steps reported pass, executed:false)
- Slow queries: total 126000 ms; top = orders-by-customer 60000 ms
  (120 ms × 500 calls)
- Capacity (orders): 40→46 GB in 30 days = 0.2 GB/day; at 100 GB capacity,
  **270 days** by linear extrapolation

## Honest limits / gates

- **Real data gate:** Erik maintains the store / exports query logs and
  stats. No DB connector is built or claimed.
- A recorded PASS means the operator reported those steps — this agent
  cannot verify a restore actually worked.
- Single JSON store, last-writer-wins.

## License

MIT — see LICENSE.
