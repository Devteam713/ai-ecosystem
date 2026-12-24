# Release Engineering Agent

Release trains/schedule, semantic versioning + changelog builder,
rollback checklist gate, and release readiness scoring. Python 3.12,
standard library only.

**Safety invariant: executes NO releases, deploys, or rollbacks.**
Every gate/score result carries `executed: false`. The rollback gate
requires a **named approver** — without one it is NO-GO. Missing data is
**unavailable**, never invented. Example data is labeled synthetic.

## Quick start

```bash
cd ~/workspace/release-engineering-agent
python3 -m releaseeng demo
python3 -m releaseeng train --start 2027-01-04 --cadence-weeks 2 --count 6
python3 -m releaseeng bump 1.2.3 minor
python3 -m releaseeng changelog --version 1.3.0 --entries "feat: add export;fix: null crash" --date 2027-01-04
python3 -m releaseeng rollback --pass trigger_confirmed,previous_version_identified,data_compatibility_checked,comms_drafted,approver_named,post_rollback_verification_planned --approver erik --version 1.2.0
python3 -m releaseeng readiness --pass tests_pass,changelog_ready,rollback_plan,monitoring_ready,approver_named --version 1.3.0
python3 -m releaseeng add --version 1.3.0 --train train-2 --planned-date 2027-01-04 --owner erik
python3 -m releaseeng list
python3 -m unittest discover -s tests -v   # 11 tests
# Store commands accept --store path (default releaseeng-store.json)
```

JSON on stdout except `changelog` (Markdown; `--json` for JSON).
Exit **0** ok (NO-GO is reported, not an error), **2** input error.

## Features and limits

- **Release trains**: cadence schedule with code-freeze 2 days before
  each release date. Schedule only.
- **Semver**: parse/bump (major/minor/patch)/compare, prerelease-aware.
- **Changelog builder**: conventional-commit entries (`feat:`, `fix(scope):`,
  `feat!:`/`BREAKING:`) grouped into Markdown + suggested bump
  (breaking→major, features→minor, else patch). Plain lines go to Other.
  No entries = unavailable, not an empty release note.
- **Rollback gate**: 6 required steps; GO only when all pass **and** an
  approver is named. Decision only — a human performs any rollback.
- **Readiness score**: weighted operator-reported checks (tests 25,
  rollback plan 20, approver 20, monitoring 15, changelog 10, docs 10);
  ready ≥90, nearly ≥70. A checklist score, not a quality guarantee.

## LangChain tools

`releaseeng/langchain_tools.py`: `plan_train`, `changelog`,
`rollback_decision`, `readiness_score`. `SYSTEM_PROMPT` requires
executed:false honesty and named-approver gating.

## Demo (real run on labeled synthetic data)

`python3 -m releaseeng demo` — **generated sample data, not any real
release history**:

- Train example from 2027-01-04, 2-week cadence: releases 01-04, 01-18,
  02-01, 02-15 (freeze 2 days prior)
- Changelog 1.3.0 example: Features/Fixes/Documentation, suggested bump minor
- Rollback gate example (all steps + named synthetic approver): **GO**,
  executed:false
- Readiness example: **90/100, ready** (missing docs_updated)

## Honest limits / gates

- **Execution gate is a feature:** cutting releases, deploying, and
  rolling back stay with Erik/humans and approved tooling.
- Checks are operator-reported; this agent runs no tests and reads no CI.
- Single JSON store, last-writer-wins.

## License

MIT — see LICENSE.
