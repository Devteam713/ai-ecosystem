# Engineering / DevOps Agent

Read-only engineering analysis over **local directories and records you
supply**: repo health scan, incident log + postmortem generator, deploy
checklist gate, tech-debt register, dependency-manifest audit, and fair
on-call rotation planner. Python 3.12, standard library only; no network,
no cloud/CI APIs, no credentials.

**Safety invariant: this agent executes NO infrastructure changes.** It
never deploys, restarts, rolls back, SSHes, or calls a provider API. The
checklist only records operator-reported pass/fail and computes a gate;
the human deploys. Scans/audits only read files. The only writes are its
own JSON store and report files you explicitly request.

Missing data is **unavailable** with a reason, never invented. The bundled
example repo/store is labeled synthetic everywhere it appears.

## Quick start

```bash
cd ~/workspace/engineering-devops-agent
python3 -m engdevops demo                          # labeled synthetic sample
python3 -m engdevops demo --real-dir ~/workspace/some-repo   # + read-only real scan, labeled
python3 -m engdevops scan path/to/repo             # repo health, JSON
python3 -m engdevops audit path/to/requirements.txt        # or package.json
python3 -m engdevops oncall --members ana,ben,cy --start 2027-01-04 --weeks 6
python3 -m engdevops checklist --pass tests_pass,backup,rollback_plan,env_vars
python3 -m engdevops add incident --title "DB down" --severity sev1 \
    --timeline "09:00 alert fired" --action "Add connection alert"
python3 -m engdevops add debt --title "Pin dependencies" --severity 3 --effort 1
python3 -m engdevops list                          # store as JSON
python3 -m engdevops postmortem INC-1              # Markdown template
python3 -m engdevops report --scan path/to/repo --manifest path/to/requirements.txt
python3 -m unittest discover -s tests -v           # 15 tests
# Store commands accept --store path/to/store.json (default engdevops-store.json)
```

JSON on stdout except `report`/`postmortem` (Markdown by default).
Exit codes: **0** ok (a NO-GO gate and heuristic findings are reported, not
errors), **2** usage/input error with a clean `error: ...` on stderr.

## Architecture

```
local dir ────────▶ core.scan_repo        tests/CI/README/LICENSE/TODO scan
manifest ─────────▶ core.audit_manifest   pinning-pattern heuristics
engdevops-store.json ▶ core               incidents, postmortems, checklist
                                          gate, tech-debt, on-call rotation
                      report.py           report assembly + Markdown
cli.py                argparse: demo/scan/audit/oncall/checklist/add/list/
                      postmortem/report
langchain_tools.py    6 tools over the same modules (plain functions if
                      langchain_core is absent) + SYSTEM_PROMPT
```

## Features, definitions, limits

- **Repo health scan** (read-only; skips `.git`, `node_modules`, venvs,
  build dirs): file count, test-file count (`test_*.py`, `*_test.py`,
  `*.test/spec.js|ts`, anything under `tests/`), CI presence
  (`.github/workflows/*.yml|yaml`, GitLab/Jenkins/Azure/Travis/Bitbucket
  files), README/LICENSE/.gitignore/manifest presence, TODO/FIXME/HACK
  counts with first-20 locations, extension histogram. Health score is a
  **labeled heuristic**: 1 point per presence check (max 6). Presence is
  not quality — a README can be empty and CI can be red; this tool does not
  run tests or read CI status.
- **Dependency audit** (`requirements.txt`, `package.json` only): findings
  for unpinned, wildcard (`*`/`latest`/`==4.*`), range-only (`>=`, `^`, `~`)
  and direct URL/VCS/file dependencies. **Heuristic pinning-pattern checks
  only — not a vulnerability scan, no live CVE claims.** For known
  vulnerabilities run a real scanner (`pip-audit`, `npm audit`); that needs
  network/advisory data this tool deliberately does not fetch.
- **Incidents + postmortems**: severity sev1–sev4, status
  open/mitigated/resolved, summary, timeline, root cause, action items
  (owner/due optional). The postmortem generator renders what is recorded
  and marks unrecorded sections **unavailable** — it does not reconstruct
  a timeline or root cause.
- **Deploy checklist**: 7 default steps (tests, changelog, backup,
  rollback plan, env vars present, monitoring, announce); required steps
  are tests/backup/rollback/env-vars. Gate is **GO** only when every
  required step is reported pass; failed *and not-run* required steps are
  named blockers. Unknown step names are errors. Recording a run to the
  store is opt-in (`--store`). Nothing is executed.
- **Tech-debt register**: severity 1–5, effort in person-days,
  priority = severity²/effort (severe-and-cheap first), total effort summed.
  A sorting aid, not a verdict.
- **On-call rotation**: each shift (default 7 days) goes to the eligible
  member with the fewest shifts so far, avoiding back-to-back when possible;
  `--unavailable name:YYYY-MM-DD` skips members covering that date. Reports
  shifts-per-member and max−min fairness (0/1 is as fair as integer shifts
  allow). If everyone is unavailable for a shift it is reported uncovered,
  never silently assigned. No paging/notification integration.

## LangChain tools

`engdevops/langchain_tools.py`: `scan_repository(path)`,
`audit_dependencies(manifest_path)`, `engineering_report(store_path)`,
`plan_oncall(members, start, weeks)`, `deploy_gate(passed, failed)`,
`incident_postmortem(store_path, incident_id)` — JSON strings, wrapped with
`@tool` when `langchain_core` is importable, plain functions otherwise.
`SYSTEM_PROMPT` (also `SYSTEM_PROMPT.md`) forbids infra changes and CVE
claims from heuristic findings, and requires synthetic data to be called
synthetic.

## Demo (real run on labeled synthetic data)

`python3 -m engdevops demo` scans `examples/synthetic_sample_repo/` and
`examples/synthetic_store.json` — **generated sample data, not Erik's or
any real system's records** (see `examples/README.md`). Rerun 2026-12-24:

- Sample repo: 8 files, 1 test file, 1 CI workflow, health **6/6**,
  TODO=2, FIXME=1, HACK=0, nothing missing from the checked list
- `requirements.txt`: 5 deps → findings unpinned 1, range-only 1,
  wildcard 1, direct-URL 1 (deliberately mixed pinning)
- `package.json`: 4 deps → wildcard 1, range-only 2
- Tech debt ranking: DEBT-2 Pin dependencies **9.0**, DEBT-1 Auth sessions
  **2.5**, DEBT-4 Dead flags **2.0**, DEBT-3 Split report module **0.8**;
  total effort 33 person-days
- Checklist example (all required steps reported pass): gate **GO** —
  a recording exercise, not a deploy
- On-call example: ana/ben/cy, 6 weekly shifts from 2027-01-04 → 2 each,
  fairness max−min 0
- Postmortem example renders INC-1's recorded timeline/root cause/actions;
  INC-2 (open, unrecorded) renders unavailable sections honestly

`demo --real-dir DIR` additionally scans a real directory read-only and
labels that section as real; it writes nothing there.

## Testing

15 tests, `python3 -m unittest discover -s tests`, stdlib `unittest`:
sample-repo scan counts, missing-piece reporting, requirements/package.json
heuristic findings + disclaimer, unsupported-manifest error, postmortem
filled vs unavailable, debt priority math, checklist GO/NO-GO/unknown-step,
add validation, on-call fairness/unavailability/uncovered shift, CLI demo
numbers, real-dir labeling, add/postmortem/checklist/report roundtrip,
exit codes, LangChain tools as plain functions.

## Honest limits / gates

- **No execution gate is a feature:** deploys, restarts, rollbacks, cloud
  changes and paging stay with Erik/humans and their approved tooling.
  This agent prepares evidence and gates; it does not act on infrastructure.
- **Real data gate:** Erik points it at a repo/manifest or maintains the
  store. No GitHub/CI/cloud connectors are built or claimed.
- Dependency findings are heuristics without advisory data; health score is
  presence-only; TODO counts include comments/docs mentions of the markers.
- Single JSON store, last-writer-wins; keep it in git if history matters.
- On-call planner does not model holidays, time zones, or escalation
  policies beyond listed unavailability.

## License

MIT — see LICENSE.
