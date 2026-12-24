# Health Agent

Health **records and administration** over records you supply as JSON:
conditions/medications/allergies register (as entered), appointment
tracker + reminders, medication schedule vs adherence log, lab-result
trends, insurance/coverage register, provider directory, and a health
document inventory. Python 3.12, standard library only; local only, no
network, no portal/insurer/pharmacy connectors.

**Explicitly NOT medical advice, diagnosis, or treatment.** Nothing
here interprets a condition, medication, or lab value. Lab flags are
arithmetic comparisons against the **user-supplied** reference range
only (`below/within/above_user_supplied_range`, or
`range_not_supplied`). For health questions, see your own clinician.
Distinct from the health-wellness agent (habits/workouts/sleep).

**PII is masked in every report** — member/group ids (`***6789`),
phone (`***-***-1234`), email (`d***@example.com`), including emails
and phone numbers embedded in free text. Missing fields are
unavailable and named with coverage counts, never invented. Bundled
examples are labeled synthetic everywhere.

## Quick start

```bash
cd ~/workspace/health-agent
python3 -m health demo
python3 -m health summary records.json [--as-of 2026-01-15] [--within-days 30]
python3 -m health appointments records.json [--as-of 2026-01-15] [--within-days 30]
python3 -m health adherence records.json [--start 2026-01-01 --end 2026-01-07]
python3 -m health labs records.json
python3 -m health documents records.json
python3 -m health providers records.json
python3 -m unittest discover -s tests -v
```

Input JSON sections (all optional): `conditions`, `medications`
(`name, dose, schedule_times|doses_per_day, start_date, end_date`),
`allergies`, `appointments` (`id, provider, type, date, time,
location, status`), `adherence_log` (`medication, date, time, taken`),
`labs` (`test, date, value, unit, reference_low, reference_high`),
`coverage` (`plan, insurer, member_id, group_id, effective_date,
end_date, phone`), `providers`, `documents` (`name, type, date,
location`). JSON on stdout; exit **0** ok, **2** error.

## What it computes

- **Register**: counts and records exactly as entered; allergies with
  no reaction recorded are named.
- **Appointments**: reminders upcoming within N days of `--as-of`
  (default today), sorted with days-until; still-scheduled-but-past
  appointments flagged **overdue**; missing dates named.
- **Adherence**: scheduled doses (schedule × active days in period)
  vs taken/missed log entries, adherence %, unrecorded doses counted
  separately (neither assumed taken nor missed). A medication with no
  schedule is **unavailable** and named; coverage stated ("2 of 3
  medications"). Period defaults to the log's own date range.
- **Labs**: per-test trend (first/latest/change/change %) and a flag
  per result vs its user-supplied range, with a coverage count
  ("3 of 5 results"). No interpretation language.
- **Coverage / providers / documents**: masked registers; document
  inventory counts by type with missing location/date named
  (references only — documents are never read, copied, or uploaded).

## Demo (real run on labeled synthetic data)

`python3 -m health demo` — **invented records**, fixed as-of dates.
Rerun 2026-12-24: register **2** conditions / **3** medications /
**2** allergies (1 missing reaction); appointments as of 2026-01-15:
**2** reminders within 30 days (5d, 26d), **1** overdue
(scheduled-but-past), 1 missing date; adherence 2026-01-01→07:
**18 of 21** scheduled doses taken = **85.7%** (1 missed logged, 2
unrecorded; covers 2 of 3 medications, Medication C has no schedule);
labs: **1** of 3 ranged results above its user-supplied range
(flag covers 3 of 5 results), Example Test A 90→110 (**+20, +22.2%**);
coverage member id shown as `***6789`; **3** documents inventoried,
1 missing location/date.

## LangChain tools

`health/langchain_tools.py`: `health_summary`,
`upcoming_appointments`, `medication_adherence`, `lab_trends_report`,
`document_inventory_report` — JSON strings, `@tool` when
`langchain_core` is importable, plain functions otherwise.
`SYSTEM_PROMPT` bars medical advice/diagnosis/interpretation, keeps
PII masked, and requires Erik's explicit approval before contacting
any provider/insurer/pharmacy or booking/cancelling/refilling
anything.

## Honest limits / gates

- No EHR/portal/insurer/pharmacy integration, no booking, refills, or
  record requests — separate, explicitly-approved steps only.
- Records are only as accurate as what is entered; this tool does not
  verify them against any source, and adherence reflects the log, not
  observed behavior.
- Your real records file is yours to keep locally; do not commit it.
  Reports mask PII, but the input file itself is unmasked — store it
  accordingly.
- Learning hook: see LEARNING.md (feedback-driven adaptation, not ML).

## License

MIT — see LICENSE.
