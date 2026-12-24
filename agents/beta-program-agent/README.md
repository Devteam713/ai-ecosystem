# Beta Program Agent

Tester roster with **PII masked in every output**, cohort/invite waves
with capacity enforcement, feedback triage with supplied sentiment tags,
bug severity scoring, and beta exit criteria tracking over a JSON store
**you own**. Python 3.12, standard library only; no database, no
connectors, no network. Original code, no vendor branding.

**This tool never sends invites and never executes a beta exit**
(`invites_sent_by_agent` / `beta_exit_executed` always `false`).
Readiness is reported for a named human's decision. Sentiment is only
what was supplied — never inferred from text. The bundled example is
labeled synthetic everywhere it appears; missing values are
**unavailable** with a reason, never invented.

## Quick start

```bash
cd ~/workspace/beta-program-agent
python3 -m betaprog demo                                     # labeled synthetic sample
python3 -m betaprog add wave --name "Cohort A" --capacity 25 --status open
python3 -m betaprog add tester --name "Jane Doe" --email jane@example.com \
    --wave-id WAVE-1 --segment smb
python3 -m betaprog add feedback --title "Checkout crashes" --category bug \
    --sentiment negative --impact 5 --frequency 4 --tester-id T-1
python3 -m betaprog add criterion --name "Open critical bugs" \
    --target 0 --current 1 --comparator "<=" --unit bugs
python3 -m betaprog list        # masked roster + waves/feedback/criteria
python3 -m betaprog triage      # category/status/sentiment/severity view
python3 -m betaprog exit        # exit-criteria readiness
python3 -m betaprog report [--format json] [--out report.md]
python3 -m unittest discover -s tests -v                     # 12 tests
# All store commands accept --store path/to/store.json
```

JSON on stdout except `report` (Markdown by default). Exit codes: **0**
ok (unavailable values are reported in-band), **2** usage/input error
with a clean `error: ...` on stderr.

## Architecture

```
beta-store.json ─▶ core.py     store load/save + validation, masking,
                               waves, triage, severity, exit criteria
                   report.py   report assembly + Markdown rendering
cli.py             argparse: demo/add/list/triage/exit/report
langchain_tools.py 4 tools over the same modules (plain functions if
                   langchain_core is absent) + SYSTEM_PROMPT
```

## Model and definitions (and their limits)

- **Tester roster**: name/email are stored locally in your JSON but
  **masked in every view, list, report, and tool output** — name →
  initials (`J. D.`), email → first character + domain
  (`j***@example.com`). Status: invited/active/inactive/completed/
  withdrawn; optional wave, segment, joined date.
- **Cohort/invite waves**: capacity + status (planned/open/closed).
  Assigning a tester to a full wave is rejected; fill % is
  assigned/capacity (withdrawn testers don't count). No capacity
  recorded → fill unavailable. Invites themselves are sent by a human
  outside this tool.
- **Feedback triage**: category (bug/feature/usability/praise/other),
  status (new/triaged/in_progress/resolved/wont_fix/duplicate), and a
  **supplied** sentiment tag (positive/neutral/negative). Untagged
  items are counted as untagged — sentiment is never inferred.
- **Bug severity** = impact (1–5) × frequency (1–5); bands ≥20 critical,
  ≥12 high, ≥6 medium, else low. Missing either input → severity
  unavailable and the bug counted as unscored; mean severity averages
  scored bugs only and says so via the unscored count.
- **Beta exit criteria**: name, target, current, comparator
  (`>=`/`<=`/`==`), unit. Each criterion is met/unmet/unavailable
  (current not recorded). All met → `ready_for_human_decision: true`;
  exiting beta remains a human decision outside this tool.

## LangChain tools

`betaprog/langchain_tools.py`: `beta_report(store_path)`,
`masked_roster(store_path)`, `feedback_triage(store_path)`,
`beta_exit_readiness(store_path)` — JSON strings, wrapped with `@tool`
when `langchain_core` is importable, plain functions otherwise.
`SYSTEM_PROMPT` (also `SYSTEM_PROMPT.md`) forbids unmasking PII and
inferring sentiment, and requires calling synthetic data synthetic every
time its numbers are quoted.

## Demo (real run on labeled synthetic data)

`python3 -m betaprog demo` runs on `examples/synthetic_beta.json` —
**generated sample data, not Erik's or any real beta's records** (see
`examples/README.md`). Rerun 2026-12-24:

- 6 testers (4 active, 1 invited, 1 completed), all masked; WAVE-1
  **6/10 = 60%** full, WAVE-2 planned 0/25
- Feedback: 7 items — 3 bugs, 2 features, 1 usability, 1 praise;
  sentiment (supplied): 2 positive, 1 neutral, 3 negative, **1 untagged**
- Bugs: 1 critical (5×4=20), 1 high (3×4=12), 1 unscored (frequency
  missing); mean scored severity **16.0**; open critical/high: FB-1, FB-2
- Exit criteria: **1/4 met**, 2 unmet, 1 unavailable (retention current
  not recorded) → not ready; `beta_exit_executed: false`

## Testing

12 tests, `python3 -m unittest discover -s tests`, stdlib `unittest`:
PII masking in report/Markdown/CLI (raw email/name asserted absent),
wave fill + capacity gate, triage numbers, severity bands + missing
unavailability, sentiment never inferred, exit readiness paths, CLI demo
numbers, add/list roundtrip, exit codes, LangChain tools as plain
functions.

## Honest limits / gates

- **Real data gate:** Erik maintains the store. No email, survey, or
  issue-tracker connectors are built or claimed; adding one is a
  separate, explicitly-approved step with its own credentials.
- Masking protects outputs, not the store file itself — the JSON holds
  whatever PII you put in it. Keep it private, and prefer tester IDs
  over real names/emails where you can.
- Severity is a triage heuristic (impact × frequency as supplied), not
  a measured defect cost. Exit criteria are only as honest as the
  current values recorded.
- Single JSON file, last-writer-wins. Keep it in git if history matters
  (and only if the PII in it belongs there).

## License

MIT — see LICENSE.
