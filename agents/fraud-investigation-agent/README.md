# Fraud Investigation Agent

Supplied-transaction anomaly flags (velocity, round amounts, duplicates,
below-threshold "structuring" pattern), pattern analysis, loss
quantification from supplied amounts, and a referral-packet **draft** —
over transactions **you supply** about **your own accounts and assets**.
Python 3.12, standard library only. Every flag is a **labeled heuristic
meaning "review"**, never a finding that fraud occurred, never an
inference of intent, and no legal conclusions. No doxxing, no third-party
personal-data aggregation. Missing data is **unavailable**, never
estimated. Counterparties/PII are masked in outputs; secret-shaped values
are refused and never echoed. Original code, no vendor branding.

The gate to real use is explicit: **Erik supplies the transaction export**
from his own account. Bundled examples are labeled synthetic everywhere.

## Quick start

```bash
cd ~/workspace/fraud-investigation-agent
python3 -m fraudinv demo
python3 -m fraudinv analyze  transactions.csv [--threshold 10000] [--velocity-count 5] [--velocity-hours 24]
python3 -m fraudinv patterns transactions.csv
python3 -m fraudinv loss     transactions.csv
python3 -m fraudinv referral transactions.csv
python3 -m unittest discover -s tests -v
```

JSON on stdout. Exit **0** ok, **2** input error (`error: ...` on stderr).

## What each command does (and its limits)

- **analyze**: flags over `txn_id, date, amount, counterparty, channel,
  description` — `velocity` (≥N same-party rows in the window, default
  5/24h), `round_amount` (whole hundreds ≥100), `possible_duplicate`
  (same party+amount+date), `below_threshold_pattern` (≥3 amounts in
  [90%, 100%) of `--threshold` within 7 days, same party). All four have
  innocent explanations; verify against source records.
- **patterns**: amount stats, masked counterparty/channel/month breakdowns,
  repeated amounts, flag counts. No external data is added.
- **loss**: flagged gross exposure plus, **only if supplied**,
  `loss_amount` / `recovered_amount` totals and net. Flagged gross is
  never assumed to be loss; without `loss_amount`, loss is unavailable.
- **referral**: assembles a `DRAFT_NOT_SENT` packet (summary, masked
  flagged rows, evidence checklist) for Erik's review. This tool sends
  nothing, names no recipient, and Erik decides whether/where it goes.

## LangChain tools

`fraudinv/langchain_tools.py`: `anomaly_flags`, `pattern_analysis`,
`loss_quantification`, `referral_packet_draft` — JSON strings,
`@tool`-wrapped when `langchain_core` is importable, plain functions
otherwise. `SYSTEM_PROMPT.md` carries the boundary rules.

## Demo (synthetic)

`python3 -m fraudinv demo` on the synthetic examples (**synthetic sample
data**, rerun 2026-12-24): 12 transactions, 10 flagged — velocity 5,
possible_duplicate 2, round_amount 2, below_threshold_pattern 3. Flagged
gross 31522.50; supplied loss 10501.00, recovered 250.00, net 10251.00.
Referral status `DRAFT_NOT_SENT`. An email in a description renders as
`***@***`. 15 tests, all passing.

## Honest limits / gates

- No bank, bureau, people-search or any external connector is built or
  claimed; adding one is a separate approved step, lawful-access only.
- Heuristic thresholds are defaults, not regulatory definitions; a
  below-threshold pattern alone proves nothing about intent.
- Masking is output hygiene, not anonymization of the source export —
  store supplied records accordingly. Preserve originals read-only with
  hashes (case-management-agent evidence register) before any referral.

## License

MIT — see LICENSE.
