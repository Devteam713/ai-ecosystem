# Examples — SYNTHETIC sample data

`synthetic_tickets.csv` is **synthetic, generated sample data** with
fictional customers. It is **not Erik's data** and not any real
business's customer records. Every number derived from it describes
the sample only.

24 tickets (12 open/reopened/pending, 12 resolved/closed) exercising
SLA breaches and at-risk timers, unassigned high-priority tickets, a
reopened complaint, low CSAT, a security flag, and two rows with
missing priority / created_at so SLA-unavailable is visible. The
`# SYNTHETIC` header comment makes the tool label it
`synthetic_sample: true` in coverage output. The demo evaluates SLA
timers at a fixed `now=2026-01-15T12:00:00` so its numbers reproduce.

Run: `python3 -m supportagent demo`
