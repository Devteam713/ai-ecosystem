# Root Cause Analysis Agent

5-whys chain builder/validation, fishbone categorization, corrective-
actions tracker and blameless postmortem **DRAFT** generator — over an
incident record **you supply** (JSON). Python 3.12, standard library
only. **No telemetry is fetched or invented**; missing data is
**unavailable**, never estimated. Original code, no vendor branding.

**SRE boundary:** no infra changes, restarts or rollbacks without
explicit authorization — this tool executes none and claims none.
Postmortems are drafts (`published: false`); a **named approver** is
required before anyone publishes, and this tool never posts or sends.

The gate to real analysis is explicit: **Erik supplies the incident
JSON** (problem, whys, factors, timeline, actions). Bundled examples are
labeled synthetic everywhere.

## Quick start

```bash
cd ~/workspace/root-cause-analysis-agent
python3 -m rcaagent demo
python3 -m rcaagent whys       incident.json
python3 -m rcaagent fishbone   incident.json
python3 -m rcaagent actions    incident.json [--as-of 2026-12-24]
python3 -m rcaagent postmortem incident.json [--as-of 2026-12-24]
python3 -m unittest discover -s tests -v
```

JSON on stdout. Exit **0** ok, **2** input error (`error: ...` on stderr).

## What each command does (and its limits)

- **whys**: validates the supplied chain — depth vs 5, missing/repeated/
  very-short answers, blame language. Last supplied answer is a root-
  cause *candidate* to confirm with evidence, not an established cause.
  Accepts `whys: [...]` or `chain: [{because: ...}]`.
- **fishbone**: buckets supplied `contributing_factors` into people /
  process / technology / environment / measurement / materials / other
  (aliases like tech/monitoring normalized; unknown → other + warning).
  Factors without supplied `evidence` are flagged unverified. An empty
  category means none supplied, not proof none exist.
- **actions**: tracker over `corrective_actions` (owner/due/status;
  open/in_progress/blocked/done, aliases normalized). Overdue judged vs
  `--as-of`, the record's `as_of`, or today (UTC). Unowned and no-due-
  date actions are flagged; nothing is assigned or changed.
- **postmortem**: blameless markdown DRAFT from the supplied record —
  summary, impact, detection, timeline, root cause + 5 whys, fishbone
  factors, went well/badly/lucky, corrective actions. Missing sections
  say unavailable; duration computed only from supplied timestamps;
  blame language flagged, never silently rewritten.

## LangChain tools

`rcaagent/langchain_tools.py`: `five_whys`, `fishbone_analysis`,
`action_tracker`, `postmortem_draft` — JSON strings, `@tool`-wrapped
when `langchain_core` is importable, plain functions otherwise.
`SYSTEM_PROMPT.md` carries the SRE boundary and no-invented-telemetry rule.

## Demo (synthetic)

`python3 -m rcaagent demo` on the synthetic example (**synthetic sample
data**, rerun 2026-12-24): 5-whys depth 5, root-cause candidate "peak-
load testing was never added to the release checklist"; fishbone 6
factors across 6 categories (materials empty, 1 unknown category
bucketed other, 3 unverified); actions 1 open / 1 in progress / 1
blocked / 1 done, CA-1 overdue, CA-3 unowned, CA-4 no due date;
postmortem draft unpublished, duration 90.0 minutes from supplied
timestamps. 17 tests, all passing.

## Honest limits / gates

- Analysis quality is whatever the supplied record says; no log, metric,
  ticket or paging connector is built or claimed.
- Validation is structural (shape, gaps, language), not causal proof.
- Publishing a postmortem, assigning actions, and any infra change are
  human steps outside this tool, gated on a named approver/authorization.

## License

MIT — see LICENSE.
