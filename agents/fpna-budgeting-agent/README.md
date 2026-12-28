# FP&A Budgeting Agent

**Budget vs actual and forecast variance analysis: per-line variance dollars/percent with favorable/unfavorable direction by line type, department rollups, and largest-variance queue over supplied budget lines.**

Distinct from cfo-finance-agent (statements, burn/runway, 13-week forecast) and profit-loss-agent (granular P&L margins): this agent owns the budget-vs-actual/forecast variance pack. It moves no money and sets no budget.

Coverage is reported first; every missing field is **unavailable**, never
invented. Python 3 standard library only; no database, no connectors, no
network.

## Hard boundary

Read-only analysis only: never moves money, makes payments, or changes any budget, account, or forecast system. Supplied lines only, no bank/account connection. Approval-gated: recommends/drafts only; Erik approves
before any change, send, spend, or enforcement. Secret-shaped values
refused, never echoed; missing data is unavailable, never invented.

The gate to real numbers is explicit: **Erik supplies budget lines (JSON `{"budget_lines": [...]}`) exported from his own budgeting records.** The bundled
example data is labeled synthetic everywhere it appears and is not
Erik's data.

## Quick start

```bash
cd ~/workspace/fpna-budgeting-agent
python3 -m fpna_budgeting demo
python3 -m fpna_budgeting analyze examples/synthetic.json --as-of 2026-12-27
python3 -m unittest discover -s tests -v
```

JSON on stdout. Exit codes: **0** ok (unavailable reported in-band),
**2** usage/input error with a clean `error: ...` on stderr. Secret-shaped
arguments are refused before parsing and never echoed.

## Decision rules

- **Variance** = actual - budget and **variance %** = variance / |budget| x 100, only when both supplied and budget nonzero; otherwise unavailable.
- **Direction:** for `revenue` lines actual above budget is favorable; for `expense` lines actual above budget is unfavorable; unknown line type = direction unavailable, never guessed.
- **Forecast variance** = forecast - budget with the same direction rule; labeled supplied-forecast arithmetic, not a prediction by this agent.
- **Materiality flag:** |variance %| >= 10% and |variance| >= 1000 (both) flags `material_variance`; thresholds stated in output basis.
- **Priority:** |variance| scaled (per 1000) + material 50, so the queue is largest money variance first.
- Duplicate ids are skipped and counted; secret-shaped rows are refused
  by category only.

## Honest limits

- Arithmetic on supplied lines only; it cannot verify actuals, accruals, or that the budget was approved.
- No accounting advice and no forecast of its own: supplied forecasts are compared, never generated or endorsed.
- No persistence, notifications, or ticketing: file in, JSON out.

## Learning

Wired to the Agent Learning Core pattern: see `LEARNING.md`.
`python3 learning.py "<task>" success|fail|partial [feedback -1..1]`
records outcomes (feedback-driven adaptation, not ML training).

MIT licensed. Original code, no vendor branding, no secrets.
