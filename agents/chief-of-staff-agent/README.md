# Chief of Staff Agent

Priorities, decisions, follow-ups, delegations, meeting prep, weekly
review and briefing packs over **local files you supply** — a workspace
JSON, meeting notes, and other agents' report files. Coverage is reported
first and every missing section/owner/deadline/agenda is marked
**unavailable**, never invented. Python 3.12, standard library only; no
database, no connectors, no network, no sends. Original code, no vendor
branding.

The gate to real use is explicit: **Erik maintains a workspace JSON**
(or exports one from wherever goals/projects/decisions live) and drops
other agents' reports in a directory. Nothing here connects to a
calendar, task app, email or chat, or claims to; the bundled example
data is labeled synthetic everywhere it appears.

## Quick start

```bash
cd ~/workspace/chief-of-staff-agent
python3 -m chiefofstaff demo                                     # labeled synthetic sample
python3 -m chiefofstaff board        path/to/workspace.json      # Eisenhower priorities
python3 -m chiefofstaff decisions    path/to/workspace.json      # decision log + follow-ups
python3 -m chiefofstaff delegations  path/to/workspace.json      # tracker + workload
python3 -m chiefofstaff weekly-review path/to/workspace.json     # 7-day review
python3 -m chiefofstaff meeting-prep path/to/notes.md            # brief from supplied notes
python3 -m chiefofstaff briefing     path/to/workspace.json --reports path/to/agent-reports/
python3 -m chiefofstaff report       path/to/workspace.json --reports path/to/agent-reports/
python3 -m chiefofstaff report       path/to/workspace.json --format json --out report.json
# Reference date for overdue/due-soon math (default: workspace as_of, else today):
python3 -m chiefofstaff board path/to/workspace.json --as-of 2026-12-24
python3 -m unittest discover -s tests -v                         # 13 tests
```

JSON on stdout except `report` (Markdown by default). Exit codes: **0** ok
(unavailable sections are reported in-band, not errors), **2** usage/input
error with a clean `error: ...` on stderr.

## Architecture

```
workspace.json ─▶ store.py       validation, coverage, as-of, due flags
                  ├─ priorities.py   Eisenhower board (goals + projects)
                  ├─ decisions.py    decision log + follow-up tracker
                  ├─ delegations.py  assignee workload, stale/overdue flags
                  ├─ review.py       7-day weekly review
                  └─ briefing.py     pack + extractive agent-report assembly
notes.md ───────▶ meetings.py    extractive meeting prep brief
report.py         full assembly + Markdown rendering
cli.py            argparse subcommands, exit-code contract
langchain_tools.py  6 tools over the same modules (plain functions if
                    langchain_core is absent) + SYSTEM_PROMPT
```

Design invariant: **coverage before conclusions.** Every result carries
section counts, missing sections and the as-of date. A missing owner,
deadline or agenda returns an `*_unavailable_reason` — the agent is
instructed (SYSTEM_PROMPT.md) to quote that reason, not fill the gap.

## Workspace format

```json
{
  "as_of": "2026-12-24",
  "goals":       [{"id","title","deadline","status","important","urgent","impact"}],
  "projects":    [same, plus "goal_id","completed_on"],
  "decisions":   [{"id","title","decision","date","owner",
                   "follow_ups":[{"title","owner","due","status","completed_on"}]}],
  "followups":   [{"title","owner","due","status","decision_id"}],
  "delegations": [{"id","task","assignee","due","status","delegated_on",
                   "updated_on","completed_on"}]
}
```

Every section is optional; an absent section is unavailable, not zero.
Dates are ISO `YYYY-MM-DD`. Status is free text — `done/complete/
completed/closed/cancelled` count as closed, anything else is open.
`"synthetic": true` (or a label containing "synthetic") marks the file as
sample data in every output.

## How each feature computes (and its limits)

- **Priorities board**: Eisenhower quadrants — Q1 urgent+important (do
  first), Q2 important (schedule), Q3 urgent (delegate), Q4 neither
  (deprioritize). Explicit `urgent`/`important` flags win; otherwise
  urgency derives from deadline (overdue or ≤7 days) and importance from
  `impact >= 4` (1–5). No signal → unranked with a reason, never guessed.
  Ranked by quadrant, then soonest deadline, then impact. Closed items
  leave the board but are counted.
- **Decision log + follow-ups**: decisions newest-first with their
  follow-ups; the tracker merges nested and top-level follow-ups and
  flags overdue, due-soon (≤7 days), missing owner, missing due date.
  A missing due date makes `overdue: null` (unavailable), not "fine".
- **Delegation tracker**: open/overdue/due-soon/stale counts, workload
  per assignee (unassigned shown as unavailable, not dropped). Stale =
  open with no `updated_on`/`delegated_on` touch in >7 days; no touch
  date → staleness unavailable.
- **Meeting prep**: extractive parse of supplied notes — title,
  `Attendees:`/`Purpose:` lines, Agenda / Open questions / Action items
  (incl. `- [ ]` checkboxes) / Blockers / Decisions sections, plus a
  prep checklist built only from what was extracted. Sections the notes
  lack are unavailable. It does not summarize or add content.
- **Weekly review**: 7-day window ending as-of — completed items,
  decisions made, overdue counts, top-5 priorities, deadlines in the
  next 7 days. Closed items/decisions without dates are counted
  separately, never assumed in-window.
- **Briefing pack**: top priorities, follow-up summary, recent
  decisions, and — if `--reports DIR` is given and contains
  `.md/.txt/.json` files — each report's title, headings, word count,
  modified time and first summary lines **verbatim** (extractive, capped
  at 200 KB/file). Missing/empty directory → unavailable section naming
  the path searched.

## LangChain tools

`chiefofstaff/langchain_tools.py`: `priorities_board_tool(path, as_of="")`,
`followup_tracker_tool`, `delegation_tracker_tool`, `weekly_review_tool`,
`meeting_prep_tool(notes_path)`, `briefing_pack_tool(path, reports_dir="",
as_of="")` — JSON strings, wrapped with `@tool` when `langchain_core` is
importable, plain functions otherwise. `SYSTEM_PROMPT` (also
`SYSTEM_PROMPT.md`) requires citing coverage and missing data, stating
explicit-vs-derived ranking basis, keeping briefs extractive, and calling
synthetic data synthetic every time its numbers are quoted.

## Demo (real run on labeled synthetic data)

`python3 -m chiefofstaff demo` runs every feature on
`examples/synthetic_workspace.json` (pinned `as_of 2026-12-24`),
`examples/synthetic_meeting_notes.md` and `examples/agent-reports/` —
**generated sample data, not Erik's or any real operation's records**
(see `examples/README.md`). Rerun 2026-12-24:

- Coverage: 2 goals, 6 projects, 2 decisions, 5 delegations;
  `followups` section absent → reported missing/unavailable
- Board: 7 open, 1 overdue, 1 closed excluded — Q1 [P1 Fix checkout bug
  (overdue), G2 Hire support contractor], Q2 [G1 Launch flagship
  product, P2 roadmap], Q3 [P3 vendor email], Q4 [P4 archive],
  P5 unranked (no priority signals — unavailable, not guessed)
- Follow-ups: 3 open, 1 overdue, 1 due soon, 1 missing owner + due date
- Delegations: 4 open, 1 overdue, 1 stale, 1 unassigned; Alex 2 open /
  1 overdue, Sam 1 open / 1 due soon
- Weekly review (2026-12-18..24): 2 completed, 1 decision, deadlines
  next 7 days [G2, P3]
- Meeting prep: 3 attendees, 3 agenda items, 2 open questions,
  2 open action items — all extracted from the sample notes
- Briefing pack: 2 synthetic agent reports assembled extractively

## Testing

13 tests, `python3 -m unittest discover -s tests`, stdlib `unittest`:
quadrant math + ranking + overdue, unranked-as-unavailable, explicit
flags beating derivation, follow-up owner/due/overdue flags, delegation
workload/stale/unassigned, meeting-prep extraction + missing-section
unavailability, weekly-review window math, briefing pack with reports
present/missing/absent, workspace validation errors, every CLI
subcommand + exit codes, demo on the synthetic examples, Markdown
report, LangChain tools as plain functions.

## Honest limits / gates

- **Real data gate:** Erik supplies/maintains the workspace JSON, notes
  and report files. No calendar/task/email/chat connectors are built or
  claimed; adding one is a separate, explicitly-approved step with its
  own credentials. This agent never sends, books or changes anything.
- Ranking quality is bounded by the flags/dates in the file: derived
  urgency/importance are stated heuristics (7-day window, impact ≥ 4),
  not judgment. Garbage dates in, flagged garbage out.
- Meeting prep and briefing packs are extractive, not summaries: they
  surface what the files say, verbatim, and cannot detect a wrong or
  stale note. Report files are read one directory deep, 200 KB cap each.
- Single-file, in-memory, read-only: right-sized for one operator's
  workspace, not a multi-user project-management system. No editing
  commands — the workspace file is the source of truth, edited by Erik
  or his other tools.

## License

MIT — see LICENSE.
