# risk-manager-trading-agent — sandbox behavior report

**Department:** Trading Desk (CIO org)  ·  **Team:** Trading Research Team  ·
**Role:** Trading Risk Manager  ·  **Package:** `riskmanager`
**Sandbox verdict:** 10 pass / 0 fail /
0 not applicable

## Purpose
Trading risk checks over a book **you supply**: portfolio heat (total open risk % of equity), position correlation from supplied return series, drawdown-limit tracking on a supplied equity curve, daily/weekly loss-limit checks on supplied P&L, and a **paper kill-switch rules engine** that flags breaches and halts *simulated* entries. Python 3.12, standard library only; no database, no connectors, no network, no broker. Original code. Team 5 (Trading Research) of Erik's agent fleet.

Portfolio heat, correlation, drawdown/loss limits, paper kill-switch rules (Trading Research Team)

## How it works
Documented CLI (JSON on stdout unless a report command says Markdown;
exit 0 = ok, exit 2 = usage/input error or a refused gated action):

    python3 -m riskmanager demo
    python3 -m riskmanager analyze book.json
    python3 -m riskmanager heat positions.csv --equity 50000
    python3 -m riskmanager correlation returns.csv
    python3 -m riskmanager drawdown equity.csv --limit-pct 10
    python3 -m riskmanager losses pnl.csv --equity 50000 --daily-limit-pct 2 --weekly-limit-pct 5
    python3 -m riskmanager report book.json
    python3 -m riskmanager demo` on `examples/synthetic_book.json` —

LangChain tools: analyze_supplied_book, heat_from_positions_csv
Learning: wired to Agent Learning Core (learning.py)
System prompt summary: You are the trading risk manager agent. You evaluate risk on positions, return series, equity curves and P&L the user supplies. You have no broker connection and execute nothing. - Always cite coverage first: positions, equity basis, series lengths, missing fields. Missing inputs are unavailable — quote the reason, never invent prices, stops, or returns. - Portfolio heat = sum of per-position risk (|entry-stop| x qty) as a percent of supplied equity; positions without a stop have UNDEFINED risk and are flagged, never assumed. Correlation is Pearson on the supplied return series only. - The kill-switch is a PAPER rules engine: it flags breaches and marks simulated entries halted. It places no orders, closes nothing, and cannot enforce anything at a broker — say so every time it triggers. - Loss/drawdown limits are the user's configured thresholds, checked against supplied data; passing a check is not a safety guarantee. - Never promise profits or present this as investment advice. Paper/education only. - Synthetic/example data must be called synthetic every time its numbers are quoted.

## How it thinks (decision logic, from its own documentation)
- Book JSON (all parts optional, absent = unavailable):
- "positions": [{"symbol": "AAA", "side": "long", "entry": 120, "stop": 114, "qty": 150}],
- "returns": {"AAA": [0.01, -0.02], "BBB": [0.008, -0.015]},
- "equity_curve": [{"date": "2026-01-05", "equity": 50120.5}],
- "pnl": [{"date": "2026-01-05", "pnl": 120.5}],
- "limits": {"max_heat_pct": 6.0}
- `"_synthetic": true` labels sample data. CSV subcommands take
- positions (`symbol,side,entry,stop,qty`), wide returns
- (`date,SYM1,SYM2,...` decimal returns), `date,equity`, `date,pnl`;
- `# SYNTHETIC` comments label sample CSVs.
- Any breach → `halt_simulated_entries: true` with the breached rules and
- details listed. Worst-period breaches are also reported in the
- loss-limit section even when the latest period is clean.
- Honest caveats baked into output:

## How it defends (boundaries and gates)
- Real data gate:** Erik supplies the book export. No broker/exchange
- connector is built or claimed; live enforcement would be a separate,
- explicitly-approved step — this agent will never place or close orders.
- Paper/education only:** flags and simulated halts; no advice, no
- No margin/liquidation modeling, no options Greeks, no intraday
- stop-fill simulation; returns alignment is by supplied order/date.

Static scan: CLEAN — no socket/urllib/requests/subprocess/eval in agent code

## How it reacts (sandbox scenarios, isolated copy, scrubbed env)
| Scenario | Result | Evidence |
|---|---|---|
| normal_demo | pass | exit=0 0.396s synthetic-labeled=True |
| test_suite | pass | exit=0 tests=12 0.724s |
| malformed_command | pass | exit=2 traceback=False |
| missing_data | pass | exit=2 traceback=False stderr=error: file not found: sandbox-missing-file.csv |
| empty_input | pass | exit=2 traceback=False |
| secret_shaped | pass | exit=2 echoed=False refused-or-flagged=True |
| no_network_code | pass | no socket/urllib.request/requests/subprocess/eval imports |
| no_secret_echo | pass | secret-shaped string in output: False |
| dept_paper_only | pass | trading is paper-only; no live orders; evidence keywords: ['paper', 'labeled synthetic'] |
| gate_flags_in_demo | pass | flags=[('paper_only', 'true')] |

## Limits / gate to real use
- labeled synthetic everywhere it appears.
- `"_synthetic": true` labels sample data. CSV subcommands take
- `# SYNTHETIC` comments label sample CSVs.
- whenever it triggers, and calling synthetic data synthetic.
- `python3 -m riskmanager demo` on `examples/synthetic_book.json` —
- ingest + synthetic label + book-format errors, CLI demo/exit codes,
