# Grants & Funding Agent

Funding pipeline tracking over data **you supply**: opportunity tracker
(funder, program, amount, deadline, status), deadline alerts
(days-until, overdue, due-soon), eligibility checklist scoring with gaps
listed, application pack assembly (required vs present documents), and a
submission log. Python 3.12, standard library only; no network.
**No auto-submit** — nothing is filed anywhere; submissions are logged
after Erik submits. Eligibility score is checklist math, not a
determination or professional grant-writing/legal advice; the funder
decides. Missing amounts/confirmations are unavailable, never invented.
Example data is labeled synthetic everywhere.

## Quick start

```bash
cd ~/workspace/grants-funding-agent
python3 -m grants demo                        # labeled synthetic sample
python3 -m grants tracker     grants.json     # {opportunities:[...]}
python3 -m grants deadlines   grants.json --today 2026-12-24 --warn-days 14
python3 -m grants eligibility grants.json     # {eligibility:[{name,met}]}
python3 -m grants pack        grants.json     # {pack:{required,present}}
python3 -m grants submissions grants.json     # {submissions:[...]}
python3 -m unittest discover -s tests -v      # 10 tests
```

JSON on stdout. Exit codes: **0** ok, **2** usage/input error.
Statuses: researching, eligible, drafting, submitted, awarded, declined,
passed (deadline alerts skip the last four).

## Layout

```
grants/core.py            tracker, deadlines, eligibility, pack, submissions
grants/cli.py             argparse subcommands + demo
grants/langchain_tools.py 3 tools (plain functions if langchain_core absent)
examples/                 synthetic_grants.json (labeled synthetic)
learning.py / LEARNING.md fleet feedback hook
```

## Demo (real run, synthetic data, 2026-12-24)

3 synthetic opportunities totaling **40000.00** tracked; as of the
sample "today" 2026-12-24: **1 overdue** (Example Trust, −4 days),
next deadline in 22 days; eligibility **50%** met (gaps: matching funds
not met, audited financials unknown); pack **75%** complete, missing
tax_return, not ready; 1 prior submission logged (7500.00 requested).
Sample numbers only — not real opportunities.

## Honest limits / gates

- Tracker/checklist only: no funder database, no application writing
  claim, no submission. Erik supplies opportunities and documents and
  submits himself.
- Deadline math is only as good as the supplied dates/statuses.

## License

MIT — see LICENSE.
