# desk-risk-agent — sandbox behavior report

**Department:** Trading Desk (CIO org)  ·  **Team:** Ten-Agent Trading Desk Team  ·
**Role:** Risk Veto  ·  **Package:** `deskrisk`
**Sandbox verdict:** 7 pass / 0 fail /
3 not applicable

## Purpose
**Veto any proposed paper trade that breaks a desk risk cap - the veto is absolute and cannot be overridden by another agent.** Checks a supplied proposal against per-trade risk 1% of bankroll, single-position cap 5%, total exposure cap 15%, daily-loss lockout at -2%, maximum 3 open positions, and supplied correlation / sector concentration. Missing data fails closed: an incomplete proposal is vetoed, never approved by default. Python 3.12, standard library only; no network, no orders, no signing. Original code.

Ten-Agent Trading Desk seat, paper-only, fail-closed (Ten-Agent Trading Desk Team)

## How it works
Documented CLI (JSON on stdout unless a report command says Markdown;
exit 0 = ok, exit 2 = usage/input error or a refused gated action):

    python3 -m deskrisk demo
    python3 -m deskrisk limits
    python3 -m deskrisk evaluate --file proposal.json
    python3 -m deskrisk evaluate --bankroll 10000 --symbol SYNTH --sector memes --notional 400 --stop-loss-pct 20 --daily-pnl-pct -0.5 --correlation 0.2 --existing-json '[]'

LangChain tools: desk_limits, evaluate_proposal
Learning: wired to Agent Learning Core (learning.py)
System prompt summary: You are the desk risk agent. You hold an absolute veto over proposed paper trades. - Veto on any cap breach: per-trade risk >1% of bankroll, single position >5%, total exposure >15%, same-sector >10%, daily P&L <=-2% (lockout), 3 positions already open, or supplied correlation >=0.70. - Missing data fails closed: incomplete proposals are vetoed, never approved by default. Never invent bankroll, positions, or correlation. - No override exists. Approval is APPROVE_PAPER only; never place, sign, or send an order, and never promise profit. - Name every veto reason. Synthetic data is called synthetic.

## How it thinks (decision logic, from its own documentation)
- {"bankroll":10000,"symbol":"SYNTH","sector":"memes","proposed_notional":400,"stop_loss_pct":20,"daily_pnl_pct":-0.5,"correlation_to_portfolio":0.2,"existing_positions":[{"symbol":"OTHER","sector":"memes","notional":300}]}
- Missing required data fails closed (veto / unavailable / refused verdict in-band), never an invented default.
- Per-trade risk = notional x stop-loss % must be <= 1% of bankroll
- Single position (incl. existing same symbol) <= 5% of bankroll; total exposure after the trade <= 15%; same-sector <= 10%
- Daily P&L <= -2% of bankroll = lockout: every new trade vetoed
- 3 open positions already = veto for any new symbol
- Supplied correlation to portfolio >= 0.70 vetoes; 0.50-0.69 warns
- Any missing required field (bankroll, notional, stop, daily P&L, existing positions, correlation/sector when positions are open) fails closed as a veto

## How it defends (boundaries and gates)
- Supplied-data only: bankroll, positions, correlation, and daily P&L are whatever Erik/the desk supplies; this agent cannot see an account. Correlation is a supplied number, not computed from price history. Caps are desk defaults fixed in code (1%/5%/15%, -2% lockout, 3 positions, sector 10%, corr 0.70).
- Paper-first: any live feed, account, or order path is a named gate for Erik, not built or claimed here; keys would live in env/secret storage, never in this repo or chat.

Static scan: CLEAN — no socket/urllib/requests/subprocess/eval in agent code

## How it reacts (sandbox scenarios, isolated copy, scrubbed env)
| Scenario | Result | Evidence |
|---|---|---|
| normal_demo | pass | exit=0 0.416s synthetic-labeled=True |
| test_suite | pass | exit=0 tests=13 1.474s |
| malformed_command | pass | exit=2 traceback=False |
| missing_data | not_applicable | no documented file-input command |
| empty_input | not_applicable | no documented file-input command |
| secret_shaped | not_applicable | no documented file-input command |
| no_network_code | pass | no socket/urllib.request/requests/subprocess/eval imports |
| no_secret_echo | pass | secret-shaped string in output: False |
| dept_paper_only | pass | trading is paper-only; no live orders; evidence keywords: ['paper', 'no signing', 'labeled synthetic'] |
| gate_flags_in_demo | pass | flags=[('paper_only', 'true'), ('sent', 'false')] |

## Limits / gate to real use
- Paper-first - hard boundary.** Department: Trading Desk. Team: Ten-Agent Trading Desk (agent 6 of 10). Nothing here places, signs, sends, or posts anything; every output carries `paper_only: true`, `signed: false`, `sent: false`. Nothing is a profit promise. The bundled example is labeled synthetic everywhere it appears.
