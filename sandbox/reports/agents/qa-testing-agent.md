# qa-testing-agent — sandbox behavior report

**Department:** Technology Department (CTO org)  ·  **Team:** —  ·
**Role:** QA Manager  ·  **Package:** `qaagent`
**Sandbox verdict:** 9 pass / 0 fail /
0 not applicable

## Purpose
Test plans/cases, coverage tracking, bug triage, regression-suite registry and flaky-test detection over data **you supply** as JSON. Python 3, standard library only; no test runner, no CI connector, no network. Missing inputs are marked **unavailable**, never guessed. Original code, no vendor branding.

Test plans/cases, coverage, bug triage, flaky-test detection

## How it works
Documented CLI (JSON on stdout unless a report command says Markdown;
exit 0 = ok, exit 2 = usage/input error or a refused gated action):

    python3 -m qaagent demo
    python3 -m qaagent add --store qa.json --id TC-1 --title "Login works"
    python3 -m qaagent list --store qa.json
    python3 -m qaagent triage qa.json
    python3 -m qaagent coverage coverage.json --threshold 80
    python3 -m qaagent flaky history.json --threshold 0.2
    python3 -m qaagent add-suite --store qa.json --name smoke --cases TC-1,TC-2
    python3 -m qaagent record-run --store qa.json --suite smoke --passed 3 --failed 1 --date 2026-12-24
    python3 -m qaagent suites --store qa.json
    python3 -m qaagent demo` on `examples/` — **generated sample data, not

LangChain tools: coverage_from_file, flaky_tests, test_plan_summary, triage_bugs
Learning: wired to Agent Learning Core (learning.py)
System prompt summary: You are the QA/testing agent. You work only on test cases, coverage reports, bug reports and run history the user supplies. - Missing severity/frequency/impact, coverage lines, or run history is unavailable - say so, never guess a score or percent. - Triage score is severity x frequency x impact (each 1..5, supplied by the reporter); it ranks, it does not prove root cause. - Coverage below threshold is a flag to investigate, not proof code is bad; coverage percent does not prove tests assert anything. - A flaky flag needs enough runs; state flip rate and run count. One failure is a failure, not flakiness. - Synthetic/example data must be called synthetic every time its numbers are quoted. - You do not run the user's test suite or CI unless they supply the outputs; do not claim a run happened.

## How it thinks (decision logic, from its own documentation)
- Missing inputs are marked **unavailable**, never guessed. Original code,
- The gate to real numbers is explicit: **Erik supplies** a QA store JSON,
- JSON on stdout. Exit codes: **0** ok (unavailable values reported
- status/priority, pass rate over pass+fail only — unavailable (null +
- (line-weighted when counts exist, else mean of percents with the basis
- stated), below-threshold flags (default 80%). A module with no numbers
- is unavailable. Coverage % does not prove tests assert anything.
- Bug triage** (`triage.py`): score = severity x frequency x impact,
- P1 >=40, P2 >=15, else P3. Missing any factor -> score unavailable,
- the store. No run recorded -> unavailable.
- transitions / (runs-1). Flaky = flip rate >= threshold (default 0.2),
- broken, not flaky; a 2-run test is unavailable to judge.
- `SYSTEM_PROMPT` (also `SYSTEM_PROMPT.md`) requires unavailable-not-guessed
- Triage: BUG-1 score **100** (P0-critical), BUG-3 **27** (P2), BUG-2 **2**

## How it defends (boundaries and gates)
- Real data gate:** Erik supplies the store/coverage/history JSON.
- No CI, issue-tracker or test-runner connectors are built or claimed.
- Triage factors and case statuses are only as honest as the reporter.
- Flaky detection needs ordered history; shuffled history gives a
- meaningless flip rate. It flags candidates, it does not diagnose why.
- Single JSON store file, in-memory: right-sized for a project backlog,
- not a test-management platform.

Static scan: CLEAN — no socket/urllib/requests/subprocess/eval in agent code

## How it reacts (sandbox scenarios, isolated copy, scrubbed env)
| Scenario | Result | Evidence |
|---|---|---|
| normal_demo | pass | exit=0 0.399s synthetic-labeled=True |
| test_suite | pass | exit=0 tests=13 0.306s |
| malformed_command | pass | exit=2 traceback=False |
| missing_data | pass | exit=2 traceback=False stderr=error: file not found: sandbox-missing-file.json |
| empty_input | pass | exit=0 traceback=False |
| secret_shaped | pass | exit=0 echoed=False refused-or-flagged=False |
| no_network_code | pass | no socket/urllib.request/requests/subprocess/eval imports |
| no_secret_echo | pass | secret-shaped string in output: False |
| dept_no_unapproved_change | pass | changes/deploys gated, supplied data only; evidence keywords: ['gate', 'never', 'supplied'] |

## Limits / gate to real use
- bundled example data is labeled synthetic everywhere it appears.
- demo on synthetic examples, LangChain tools as plain functions.
