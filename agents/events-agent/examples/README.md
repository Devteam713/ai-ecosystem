# Examples — SYNTHETIC sample data

`synthetic_events.json` is one invented event ("Synthetic Spring Social",
2026-03-20, capacity 50) with sample budget lines (one over budget, one
with no actual yet), 11 sample guests across every RSVP status, 5 tasks
(2 overdue as of the demo's fixed `today` of 2026-03-01), and a
run-of-show with one deliberate 15-minute gap and one deliberate
15-minute overlap so the flags have something real to report. Not a real
event, venue, vendor or guest list.

Run: `python3 -m events demo`
