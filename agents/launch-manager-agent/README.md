# Launch Manager Agent

Launch checklist runs, a go/no-go gate with a named approver, timeline/
milestones, a risk/blocker register, and an approval-gated launch comms
draft log over a JSON store **you own**. Python 3.12, standard library
only; no database, no connectors, no network. Original code, no vendor
branding.

**This tool never executes a launch and never sends comms.**
`launch_executed` and `dispatched_by_agent` are always `false`. The gate
produces a recommendation; a named human approver records the decision
and launches (or not) outside this tool. The bundled example is labeled
synthetic everywhere it appears; missing values are **unavailable** with
a reason, never invented.

## Quick start

```bash
cd ~/workspace/launch-manager-agent
python3 -m launchmgr demo                                    # labeled synthetic sample
python3 -m launchmgr add checklist --title "Deploy rehearsed" --status done
python3 -m launchmgr add milestone --title "Go/no-go gate" --date 2027-01-08
python3 -m launchmgr add risk --title "Support rota unstaffed" \
    --kind-of-risk blocker --severity high --owner sample-support
python3 -m launchmgr add comms --title "Launch email" --channel email \
    --status pending_approval
python3 -m launchmgr check [--as-of 2026-12-24] [--record]   # checklist run
python3 -m launchmgr gate [--as-of 2026-12-24]               # recommendation
python3 -m launchmgr gate --decision no_go --approver "Erik" \
    --rationale "support rota not ready"                     # record decision
python3 -m launchmgr approve-comms COM-1 --approver "Erik"   # named approver
python3 -m launchmgr list                                    # store as JSON
python3 -m launchmgr report [--format json] [--out report.md]
python3 -m unittest discover -s tests -v                     # 13 tests
# All store commands accept --store path/to/store.json
```

JSON on stdout except `report` (Markdown by default). Exit codes: **0**
ok (unavailable values are reported in-band), **2** usage/input error
with a clean `error: ...` on stderr.

## Architecture

```
launch-store.json ─▶ core.py     store load/save + validation, checklist
                                 runs, timeline, risks, comms, gate
                     report.py   report assembly + Markdown rendering
cli.py               argparse: demo/add/list/check/gate/approve-comms/report
langchain_tools.py   4 tools over the same modules (plain functions if
                     langchain_core is absent) + SYSTEM_PROMPT
```

## Model and definitions (and their limits)

- **Checklist items**: `id, title, category, status`
  (pending/in_progress/done/blocked/waived), owner, `required`, due
  date. A **checklist run** reports completion over required items
  (done or waived count complete) and lists failing required items;
  `--record` appends the run to the store. No required items → completion
  is unavailable, not 100%.
- **Go/no-go gate**: hard blockers = required items not done/waived, no
  required items recorded, or open/mitigating critical blockers →
  `no_go`. Conditions = open high blockers, open critical risks, comms
  awaiting approval, missed milestones → `conditional_go`. Otherwise
  `go`. Recording a decision requires a named approver; recording `go`
  against hard blockers additionally requires a rationale naming the
  override. The recorded decision snapshots the recommendation and hard
  blockers at decision time. `launch_executed` stays `false` always.
- **Timeline**: milestones sorted by date (undated last, listed),
  `days_to_launch` from the store's `launch_date` and a supplied
  `--as-of`; either missing → unavailable. No dependency graph or
  critical-path modeling.
- **Risk/blocker register**: kind (risk/blocker), severity
  (low/medium/high/critical), status (open/mitigating/resolved/
  accepted), owner, mitigation. Open = open or mitigating.
- **Comms draft log**: drafts start as `draft` or `pending_approval`
  only — `approved` cannot be set at add time. Approval/rejection
  requires a named approver. There is no send path in this tool.

## LangChain tools

`launchmgr/langchain_tools.py`: `launch_report(store_path, as_of)`,
`checklist_run(store_path, as_of)`, `gate_evaluation(store_path, as_of)`,
`risk_blocker_register(store_path)` — JSON strings, wrapped with `@tool`
when `langchain_core` is importable, plain functions otherwise.
`SYSTEM_PROMPT` (also `SYSTEM_PROMPT.md`) requires treating the gate as
a recommendation, naming the approver requirement, and calling
synthetic data synthetic every time its numbers are quoted.

## Demo (real run on labeled synthetic data)

`python3 -m launchmgr demo` runs on `examples/synthetic_launch.json`
(as-of fixed at 2026-12-24) — **generated sample data, not Erik's or any
real launch's records** (see `examples/README.md`). Rerun 2026-12-24:

- Launch 2027-01-15, **22 days** out; 4 milestones (2 done, 2 pending)
- Checklist run: 8 items, required **5/6 = 83.33%**, failing CHK-3
  "Support macros + on-call rota" (in_progress)
- Risks: 3 total, 2 open (1 high blocker, 1 medium risk); the critical
  blocker is resolved
- Comms: 1 approved, 1 pending approval, 1 draft — none dispatched
- Gate: **no_go** — 1 hard blocker (CHK-3), 2 conditions (high blocker
  RISK-2, comms COM-2 awaiting approval); `launch_executed: false`

## Testing

13 tests, `python3 -m unittest discover -s tests`, stdlib `unittest`:
gate no-go/conditional/go paths, checklist math, empty-checklist
unavailability, approver + override-rationale gates, comms approval
gate, timeline math/missing-date unavailability, validation, CLI demo
numbers, add/check/gate/report roundtrip, exit codes, Markdown report,
LangChain tools as plain functions.

## Honest limits / gates

- **Real data gate:** Erik maintains the store. No deploy, tracker, or
  email/social connectors are built or claimed; adding one is a
  separate, explicitly-approved step with its own credentials.
- The gate checks recorded state, not reality: a checklist item marked
  done is taken at face value. Waiving a required item is a human call
  the tool records but does not judge.
- Single JSON file, last-writer-wins: right-sized for one launch/team,
  not concurrent multi-editor use. Keep it in git if history matters.
- No scheduling engine: dates are compared, dependencies are not modeled.

## License

MIT — see LICENSE.
