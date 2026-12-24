# Examples — SYNTHETIC sample data

Everything in this directory is **synthetic, generated sample data**. It is
**not Erik's data** and not any real operation's records. It exists so the
demo and tests have something to compute on; every number derived from it
describes the sample only. The workspace pins `as_of: 2026-12-24` so overdue
and due-soon flags are reproducible.

- `synthetic_workspace.json` — 2 goals, 6 projects (1 done, 1 deliberately
  unrankable), 2 decisions with follow-ups (1 overdue, 1 missing owner/due),
  5 delegations (1 overdue + stale, 1 unassigned, 1 done).
- `synthetic_meeting_notes.md` — sample notes with attendees, purpose,
  agenda, questions, checkbox actions and a blocker.
- `agent-reports/` — two labeled synthetic agent reports for the
  briefing-pack assembly demo.

Run: `python3 -m chiefofstaff demo`
