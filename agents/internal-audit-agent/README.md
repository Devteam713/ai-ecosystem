# Internal Audit Agent

Internal-audit work organiser over data **you supply** as JSON: audit
universe and plan coverage, control-testing checklists, findings
register with severity, management-action tracking with overdue flags,
an evidence inventory (**references/hashes only**), and a Markdown
report builder. Python 3.12, standard library only; no database, no
connectors, no network. Original code, no vendor branding.

**Independence note:** internal audit must be organisationally
independent of the activities it audits and report to a level that can
act on findings. This tool records work; it cannot create or verify
that independence, and **nothing here is an audit opinion, assurance,
or certification**. Test results and severities are auditor-recorded —
a "pass" means the record says pass. Missing fields are reported
**unavailable** with a reason, never invented: an unrecorded test
result is never a pass, and an action with no due date cannot be
called on-track. The bundled example data is labeled synthetic
everywhere it appears.

## Quick start

```bash
cd ~/workspace/internal-audit-agent
python3 -m internalaudit demo                             # synthetic
python3 -m internalaudit universe  path/to/audit.json
python3 -m internalaudit plan      path/to/audit.json --as-of 2026-02-01
python3 -m internalaudit checklist path/to/audit.json
python3 -m internalaudit findings  path/to/audit.json --as-of 2026-02-01
python3 -m internalaudit actions   path/to/audit.json --as-of 2026-02-01
python3 -m internalaudit evidence  path/to/audit.json
python3 -m internalaudit report    path/to/audit.json            # Markdown
python3 -m internalaudit report    path/to/audit.json --format json --out r.json
python3 -m unittest discover -s tests -v                          # 11 tests
```

JSON on stdout except `report` (Markdown by default). Exit codes: **0**
ok (unavailable in-band), **2** usage/input error. Evidence entries
carrying content/secret fields (`content`, `password`, `token`, …)
are **refused at load** — evidence is inventoried by reference and
optional sha256 only; a well-formed hash is *not* verified against any
file (no file is accessed).

## Input format

```json
{"_label": "optional; propagated to output",
 "universe": [{"id": "E-001", "name": "...", "owner": "...",
               "risk_rating": "high"}],
 "plan":     [{"id": "P-001", "entity_id": "E-001", "title": "...",
               "status": "in_progress", "scheduled_date": "2026-01-10"}],
 "tests":    [{"id": "T-001", "control_id": "C-001", "entity_id": "E-001",
               "procedure": "...", "sample_size": 25, "result": "pass",
               "evidence_ids": ["EV-001"]}],
 "findings": [{"id": "F-001", "title": "...", "entity_id": "E-001",
               "severity": "high", "status": "open",
               "raised_date": "2025-12-01", "repeat": true}],
 "actions":  [{"id": "A-001", "finding_id": "F-001", "action": "...",
               "owner": "...", "status": "in_progress",
               "due_date": "2026-01-15"}],
 "evidence": [{"id": "EV-001", "reference": "vault://audit/...",
               "description": "...", "test_id": "T-001",
               "sha256": "<64 hex, optional>"}]}
```

Severities: critical/high/medium/low. Test results:
pass/fail/not_tested/n/a or null (= unavailable).

## Architecture

```
audit.json ─▶ core.py   load/validate (evidence content refused),
                        universe, plan coverage, checklist, findings,
                        actions, evidence inventory, report builder
cli.py            argparse subcommands, exit-code contract
langchain_tools.py  6 tools over core (plain functions if
                    langchain_core is absent) + SYSTEM_PROMPT
learning.py       fleet learning feedback hook (see LEARNING.md)
```

## Demo (real run on labeled synthetic data, 2026-12-24)

`python3 -m internalaudit demo` on `examples/synthetic_audit.json`
(invented data, as-of 2026-02-01): 4 universe entities, 50.0% plan
coverage (unplanned E-002, E-004), overdue plan item P-002; tests
pass 1 / fail 1 / unavailable 1; findings high 1 / medium 1 /
unavailable 1, open critical/high F-001 (repeat, 62 days old); overdue
action A-001 (17 days); 3 evidence items, one unlinked, one missing a
hash, one malformed hash — all named.

## Honest limits

- Organises auditor-recorded data; it does not perform audit
  procedures, sample, or judge control effectiveness.
- No assurance, opinion, or standards-compliance claim (IIA or other).
- Coverage % counts entities with any plan item; it says nothing
  about audit quality or depth.
- Nothing connects to an audit-management platform; the gate to real
  numbers is Erik supplying a real audit JSON.

MIT licensed (see LICENSE).
