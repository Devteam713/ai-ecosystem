# QA/Testing Agent

Test plans/cases, coverage tracking, bug triage, regression-suite registry
and flaky-test detection over data **you supply** as JSON. Python 3,
standard library only; no test runner, no CI connector, no network.
Missing inputs are marked **unavailable**, never guessed. Original code,
no vendor branding.

The gate to real numbers is explicit: **Erik supplies** a QA store JSON,
a coverage report (e.g. coverage.py JSON), and/or run-history JSON from
his own CI. Nothing here runs a test suite or claims a run happened;
bundled example data is labeled synthetic everywhere it appears.

## Quick start

```bash
cd ~/workspace/qa-testing-agent
python3 -m qaagent demo                                   # labeled synthetic sample
python3 -m qaagent add --store qa.json --id TC-1 --title "Login works" \
    --steps "Open login;Submit valid creds" --expected "Dashboard" \
    --priority critical --status pass
python3 -m qaagent list --store qa.json                   # cases + plan summary
python3 -m qaagent triage qa.json                         # bugs ranked (or a bugs list file)
python3 -m qaagent coverage coverage.json --threshold 80  # coverage.py or simple JSON
python3 -m qaagent flaky history.json --threshold 0.2     # flip-rate detection
python3 -m qaagent add-suite --store qa.json --name smoke --cases TC-1,TC-2
python3 -m qaagent record-run --store qa.json --suite smoke --passed 3 --failed 1 --date 2026-12-24
python3 -m qaagent suites --store qa.json
python3 -m unittest discover -s tests -v
```

JSON on stdout. Exit codes: **0** ok (unavailable values reported
in-band), **2** usage/input error with a clean `error: ...` on stderr.

## What it computes (and limits)

- **Test cases/plans** (`cases.py`): id, title, steps, expected,
  priority (critical/high/medium/low), status
  (not_run/pass/fail/blocked/skipped). Plan summary: counts by
  status/priority, pass rate over pass+fail only — unavailable (null +
  reason) when nothing has run, never 0% by default.
- **Coverage** (`coverage.py`): accepts coverage.py JSON
  (`files -> summary`), `{"module": {"covered": n, "total": m}}`,
  `{"module": pct}`, or a list of module rows. Per-module %, overall %
  (line-weighted when counts exist, else mean of percents with the basis
  stated), below-threshold flags (default 80%). A module with no numbers
  is unavailable. Coverage % does not prove tests assert anything.
- **Bug triage** (`triage.py`): score = severity x frequency x impact,
  each 1..5 **supplied by the reporter** (max 125); bands P0 >=80,
  P1 >=40, P2 >=15, else P3. Missing any factor -> score unavailable,
  not estimated. Ranking aid, not root-cause proof.
- **Regression registry** (`regression.py`): suites with case-id lists,
  last-run pass/fail/date/pass-rate, unknown case ids flagged against
  the store. No run recorded -> unavailable.
- **Flaky detection** (`flaky.py`): run history as
  `{"test_id": ["pass","fail",...]}` or ordered
  `[{"test": id, "result": "pass"}]` rows. Flip rate =
  transitions / (runs-1). Flaky = flip rate >= threshold (default 0.2),
  >=3 runs (default), and both outcomes seen — an always-failing test is
  broken, not flaky; a 2-run test is unavailable to judge.

## LangChain tools

`qaagent/langchain_tools.py`: `coverage_from_file`, `triage_bugs`,
`flaky_tests`, `test_plan_summary` — JSON strings, wrapped with `@tool`
when `langchain_core` is importable, plain functions otherwise.
`SYSTEM_PROMPT` (also `SYSTEM_PROMPT.md`) requires unavailable-not-guessed
and synthetic labeling.

## Demo (real run on labeled synthetic data)

`python3 -m qaagent demo` on `examples/` — **generated sample data, not
Erik's or any real project's records** (see `examples/README.md`).
Rerun 2026-12-24:

- Plan: 6 cases (3 pass, 1 fail, 1 blocked, 1 not_run), pass rate **75.0%**
- Triage: BUG-1 score **100** (P0-critical), BUG-3 **27** (P2), BUG-2 **2**
  (P3), BUG-4 unavailable (no severity/frequency/impact supplied)
- Coverage: overall **78.86%** (276/350 lines); below 80%:
  `app/checkout.py` (61%), `app/search.py` (78%)
- Suites: smoke 3/3 pass (100%), regression-full 3 pass / 1 fail (75%)
- Flaky: `test_search_timeout` flip rate **0.8571** (6 flips / 7
  transitions, 8 runs); stable and always-failing tests not flagged;
  2-run test unavailable to judge

## Testing

13 tests, `python3 -m unittest discover -s tests`, stdlib `unittest`:
case add/summary/duplicate/bad-priority, pass-rate unavailability,
coverage.py + simple formats + missing module, triage scoring/bands/
missing-input refusal, suite registry + unknown cases, flaky flip rate
(both formats, always-fail not flaky), every CLI path + exit codes,
demo on synthetic examples, LangChain tools as plain functions.

## Honest limits / gates

- **Real data gate:** Erik supplies the store/coverage/history JSON.
  No CI, issue-tracker or test-runner connectors are built or claimed.
- Triage factors and case statuses are only as honest as the reporter.
- Flaky detection needs ordered history; shuffled history gives a
  meaningless flip rate. It flags candidates, it does not diagnose why.
- Single JSON store file, in-memory: right-sized for a project backlog,
  not a test-management platform.

## License

MIT — see LICENSE.
