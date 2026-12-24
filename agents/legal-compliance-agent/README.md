# Legal & Compliance Agent

**Tracking only — not legal advice.** A contract register, obligation/
deadline tracker, compliance checklist runs, document inventory with
versioning, and risk-register scoring over a JSON register **you
supply**. It records dates, owners and statuses and does date/score
arithmetic on them. It does **not** interpret contract clauses, judge
whether anything is legally compliant, or draft/redline contracts or
legal documents, and it makes no such claims. For legal questions,
consult qualified counsel.

Python 3.12, standard library only; no database, no connectors, no
network, no secrets. Original code, no vendor branding. Every missing
section/field is reported **unavailable** with a reason, never invented;
the bundled example data is labeled synthetic everywhere it appears.

The gate to real records is explicit: **Erik supplies the register**
(his contracts/obligations/documents as JSON in the schema below).
Nothing here connects to a DMS, e-signature, court or filing system or
claims to.

## Quick start

```bash
cd ~/workspace/legal-compliance-agent
python3 -m legalcompliance demo                                  # labeled synthetic sample
python3 -m legalcompliance analyze     path/to/register.json     # everything, JSON
python3 -m legalcompliance contracts   path/to/register.json --window-days 90
python3 -m legalcompliance obligations path/to/register.json --window-days 30
python3 -m legalcompliance checklists  path/to/register.json
python3 -m legalcompliance documents   path/to/register.json
python3 -m legalcompliance risks       path/to/register.json
python3 -m legalcompliance report      path/to/register.json     # Markdown
python3 -m legalcompliance report      path/to/register.json --format json --out report.json
python3 -m legalcompliance analyze     path/to/register.json --as-of 2027-01-15
python3 -m unittest discover -s tests -v                         # 13 tests
```

`--as-of` defaults to the register's own `as_of`, else today. JSON on
stdout except `report` (Markdown by default). Exit codes: **0** ok
(unavailable sections are reported in-band, not errors), **2**
usage/input error with a clean `error: ...` on stderr. Every output
carries the tracking-only disclaimer.

## Register schema

All sections optional; a missing section is unavailable, not empty-by-
assumption. Dates are ISO `YYYY-MM-DD`; unparseable dates count as
missing for that field, never guessed.

```json
{
  "_synthetic": true,
  "as_of": "2026-12-24",
  "contracts":   [{"id", "title", "parties": ["..."], "start_date",
                   "end_date", "renewal_date", "notice_days",
                   "status", "value"}],
  "obligations": [{"id", "title", "contract_id", "owner", "due_date",
                   "status", "recurrence"}],
  "checklists":  [{"id", "title", "run_date", "owner",
                   "items": [{"label", "status": "pass|fail|na|pending"}]}],
  "documents":   [{"id", "title", "version", "location", "updated_date",
                   "owner"}],
  "risks":       [{"id", "title", "category", "likelihood": 1-5,
                   "impact": 1-5, "owner", "status", "mitigation"}]
}
```

## What each register computes (and its limits)

- **Contracts** (`contracts.py`): state from supplied status/dates
  (active / expired / not_yet_started / terminated / unknown_dates);
  renewal-or-expiry alerts within `--window-days` (default 90);
  notice deadline = renewal date − `notice_days` when both are supplied
  (otherwise unavailable), with `notice_deadline_passed` flagged;
  missing parties/dates listed per contract; total `value` only over
  contracts carrying a numeric value, basis stated, currency as supplied
  and not converted. Whether a contract auto-renews or can be
  terminated is **not** determined — alerts are date arithmetic only.
- **Obligations** (`obligations.py`): overdue / due_soon (default 30d) /
  upcoming / completed / no_due_date, days-until-due, open counts by
  owner (missing owner shown as such). `recurrence` is recorded as
  supplied; future occurrences are not generated.
- **Checklists** (`checklists.py`): per-run completion % and pass rate
  `pass / (pass + fail)` (na/pending excluded, basis stated), failed
  items named, unknown statuses counted as pending and listed. A run
  with no pass/fail items reports its rate unavailable. Scores report
  what was recorded; underlying compliance is not verified.
- **Documents** (`documents.py`): rows sharing an `id` (else title) are
  versions of one document; highest parseable version is latest
  (`2.0` > `1.10`), the rest superseded; duplicate versions, missing
  location and missing/unparseable version counted. Locations are
  recorded, never fetched or verified to exist; documents are not opened.
- **Risks** (`risks.py`): score = likelihood × impact, each an integer
  1–5 as supplied; bands 1–4 low, 5–9 medium, 10–16 high, 17–25
  critical; top risks ranked; risks without mitigation listed. Missing
  or out-of-range inputs make that score unavailable and exclude it from
  the average, with the unscored count stated. The score ranks the
  register as recorded — it is not a legal risk opinion.

Design invariant: **coverage before conclusions.** Every result carries
section counts, missing sections and parse errors; anything absent
returns `{"value": null, "available": false, "reason": "..."}` and the
agent is instructed (SYSTEM_PROMPT.md) to quote that reason.

## Architecture

```
register.json ─▶ ingest.py      schema/coverage, synthetic label, dates
                 ├─ contracts.py    register + renewal/expiry/notice alerts
                 ├─ obligations.py  overdue/due-soon tracker, by owner
                 ├─ checklists.py   runs, completion + pass rates
                 ├─ documents.py    inventory, latest/superseded versions
                 ├─ risks.py        likelihood x impact scoring + bands
                 └─ report.py       analyze() assembly + Markdown
cli.py            argparse subcommands, exit-code contract
langchain_tools.py  4 tools over the same modules (plain functions if
                    langchain_core is absent) + SYSTEM_PROMPT
```

## LangChain tools

`legalcompliance/langchain_tools.py`: `analyze_register(path, as_of="")`,
`contract_alerts(path, as_of="", window_days=90)`,
`obligation_deadlines(path, as_of="", window_days=30)`,
`risk_scores(path)` — JSON strings, wrapped with `@tool` when
`langchain_core` is importable, plain functions otherwise.
`SYSTEM_PROMPT` (also `SYSTEM_PROMPT.md`) states tracking-only/not legal
advice, no clause interpretation or drafting, coverage-first reporting,
and synthetic labeling.

## Demo (real run on labeled synthetic data)

`python3 -m legalcompliance demo` runs the full pipeline on
`examples/synthetic_register.json` — **invented parties/dates/amounts,
fixed as-of 2026-12-24, not Erik's or any real organisation's records**
(see `examples/README.md`). Rerun 2026-12-24:

- Coverage: contracts 5, obligations 5, checklists 2, documents 7 rows,
  risks 4; no missing sections
- Contracts: active 2, expired 1, unknown_dates 1, terminated 1; **1
  alert** — C1 renewal/expiry 2027-02-01 (39d) and notice deadline
  2027-01-02, both within 90d; total value 18,000 over the 2 of 5
  contracts carrying a value; 1 contract missing dates
- Obligations: overdue 1 (O1, due 2026-12-01), due_soon 1, upcoming 1,
  completed 1, no_due_date 1; open by owner Owner A 2, Owner B 1,
  no owner 1
- Checklists: items pass 3 / fail 1 / na 1 / pending 2; overall pass
  rate **75.0%**; K1 has the failure, K2 incomplete
- Documents: 3 documents, 7 version rows, 4 superseded; 1 missing
  location, 1 missing version, D3 has duplicate version "1"
- Risks: 3 scored / 1 unscored (likelihood 9, out of 1–5 → unavailable);
  bands critical 1 / medium 1 / low 1; average score **11.0**; top R1
  20 (critical); R3 has no mitigation recorded

## Testing

13 tests, `python3 -m unittest discover -s tests`, stdlib `unittest`:
ingest + synthetic labeling + coverage, bad-input errors, date parsing,
contract alerts/expiry/notice-deadline/missing-dates math, missing
section/value unavailability, obligation states + owners, checklist
completion/pass-rate/unknown statuses, document versioning (latest,
duplicates, missing location/version), risk scoring/bands/unscored,
report disclaimer + synthetic labeling, every CLI subcommand + exit
codes, demo on the synthetic register, LangChain tools.

## Honest limits / gates

- **Not legal advice, no drafting:** no clause interpretation, compliance
  determination, contract drafting/redlining, filing, or e-signature —
  by design, not as a missing feature to imply otherwise.
- **Real-data gate:** Erik supplies the register JSON. No DMS, calendar,
  email, court or vendor connectors are built or claimed; adding one is
  a separate, explicitly-approved step with its own credentials.
- Dates/statuses/owners are only as good as the register: the tool
  cannot detect an unrecorded contract, a wrong date, or an obligation
  nobody entered. No reminders are sent — output is a report to act on.
- Single-file, in-memory: right-sized for a small-business register
  (hundreds to thousands of rows), not a matter-management system.
  No access control; treat a real register file as sensitive and store
  it accordingly.

## License

MIT — see LICENSE.
