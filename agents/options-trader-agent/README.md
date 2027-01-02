# Options Trader Agent

Options math for **paper trading and education**: Black-Scholes pricing
and Greeks, implied-volatility solving, strategy expiry payoffs, risk
checks, and a paper position tracker over a JSON file you supply.
Python 3.12, standard library only; no network, no database.
Original code, no vendor branding.

> **PAPER / EDUCATION ONLY.** This tool cannot place live orders, does
> not connect to any broker or exchange, and uses no API keys — those
> capabilities do not exist here, they are not merely switched off.
> Nothing it outputs promises, predicts or implies profit. Payoffs and
> max profit/loss are arithmetic at expiry before fees, slippage and
> taxes; model prices are estimates under the assumptions below, not
> market quotes. Whether any real trade is suitable, permitted or
> affordable is outside this tool entirely.

The gate to real numbers is explicit: **you supply the inputs** (spot,
strike, time, rate, volatility, premiums, or a positions JSON). Missing
inputs are reported **unavailable** with a reason, never invented, and
the bundled example is labeled synthetic everywhere it appears.

## Quick start

```bash
cd ~/workspace/options-trader-agent
python3 -m optionstrader demo                     # labeled synthetic sample
python3 -m optionstrader price --kind call --spot 100 --strike 100 \
    --years 0.0822 --rate 0.03 --volatility 0.20  # price + Greeks
python3 -m optionstrader iv --kind call --spot 100 --strike 100 \
    --years 0.0822 --rate 0.03 --market-price 2.41
python3 -m optionstrader strategy --strategy iron_condor \
    --strikes 90,95,105,110 --premiums 0.5,1.5,1.5,0.5 --account-size 10000
python3 -m optionstrader strategy --strategy vertical --kind call \
    --strikes 100,110 --premiums 4.0,1.5
python3 -m optionstrader strategy --strategy single --kind call \
    --side short --strikes 110 --premiums 1.5     # naked: flagged unlimited
python3 -m optionstrader risk --strategy straddle \
    --strikes 100 --premiums 3.0,2.8
python3 -m optionstrader positions examples/synthetic_positions.json \
    --spot 100 --volatility 0.20 --rate 0.03
python3 -m unittest discover -s tests -v          # 16 tests
```

JSON on stdout. Exit codes: **0** ok (unavailable results are reported
in-band, not errors), **2** usage/input error with a clean `error: ...`
on stderr.

Strategy strike/premium order: `single` `[K]`; `vertical`
`[long_K, short_K]` (same `--kind`); `straddle` `[K]` with premiums
`[call, put]`; `strangle` `[put_K, call_K]` / `[put_prem, call_prem]`;
`iron_condor` `[put_long, put_short, call_short, call_long]` with
premiums in the same leg order. `--side` applies to
single/straddle/strangle; `--quantity` is contracts per leg
(100-share multiplier).

## Architecture

```
inputs you supply ─▶ pricing.py     Black-Scholes (European) price,
                                    Greeks, IV solver (Newton kept in
                                    bounds + bisection fallback)
                     strategies.py  legs, expiry payoff (piecewise
                                    linear), exact max profit/loss,
                                    breakevens, payoff table, builders
                     risk.py        defined-risk flag, naked/unlimited
                                    warnings, assignment note, max-loss
                                    % of a stated account size
                     positions.py   paper positions JSON: P&L at expiry
                                    + mark-to-model, coverage-labeled
                                    totals, missing = unavailable
cli.py               argparse subcommands, exit-code contract
langchain_tools.py   4 tools over the same modules (plain functions if
                     langchain_core is absent) + SYSTEM_PROMPT
```

Design invariants: **unlimited is null + a flag, never a large invented
number**; a partial positions total always carries its coverage
(e.g. `5/6 positions`); an IV that no volatility can reproduce is
`available: false` with the no-arbitrage bounds, not a guess.

## Model, Greeks, IV — definitions and limits

Black-Scholes, European exercise, constant volatility/rate, optional
continuous dividend yield (`--dividend-yield`). Greeks: delta, gamma,
theta (per year and per calendar day), vega and rho (per 1.00 change,
with per-1pt variants). At expiry or zero volatility, gamma/theta/
vega/rho are reported unavailable rather than as fake smooth numbers.
The IV solver runs Newton steps constrained to a live bracket inside
`[1e-6, 5.0]` volatility with bisection fallback, checks the price
against no-arbitrage bounds first, and reports non-convergence or an
out-of-bounds price in-band.

Honest model limits: listed US equity options are usually
**American-style** — early assignment (notably ITM short calls before
an ex-dividend date) and pin risk are warned about in risk output but
not modeled. No volatility smile/skew, no discrete dividends, no
bid/ask spread, commissions, slippage, liquidity, taxes, corporate
actions, or margin rules. A premium you type in is taken at face
value; the tool cannot know whether it was ever actually available.

## Strategies and risk checks

Builders: single long/short, vertical spreads, straddle, strangle,
iron condor. Max profit/loss and breakevens are exact for the
piecewise-linear expiry payoff (extrema at breakpoints or in the tail,
whose direction is the asymptotic slope), and the payoff table is over
a configurable price grid (`--low/--high/--steps`).

Risk output states `defined_risk`, `unlimited_loss/profit`, max
profit/loss, breakevens, net debit/credit, and warnings: **UNLIMITED
LOSS** and **NAKED SHORT CALL** when short calls exceed long calls
(covered only if you actually hold shares, which this tool cannot
verify), short-put assignment exposure (finite but large), the
American-assignment/pin-risk note for any short leg, "net credit is
not profit", and the not-modeled list. With `--account-size`, a finite
max loss is also shown as a percentage of that stated account;
unlimited loss gets no percentage, because it has none.

## Paper positions

JSON: `{"label": "...", "positions": [{"id", "underlying", "kind",
"side", "strike", "premium", "quantity", "years_to_expiry"}, ...]}`
(a bare list also works). A label containing `SYNTHETIC` marks the book
synthetic in every output. Evaluation needs a spot per underlying
(`--spot` for all, or `--spots SYNTH=100,XYZ=42`) for expiry P&L, and
additionally volatility + time (CLI `--years` or each position's
`years_to_expiry`) for mark-to-model; whatever is missing is
unavailable per position with the reason, and totals carry coverage.

## LangChain tools

`optionstrader/langchain_tools.py`: `price_option(kind, spot, strike,
years, rate, volatility, dividend_yield)`,
`solve_implied_volatility(kind, market_price, spot, strike, years,
rate)`, `strategy_payoff(strategy, strikes, premiums, kind, side,
quantity)` (comma-separated strikes/premiums), `paper_positions(path,
spot, volatility, rate)` — JSON strings, wrapped with `@tool` when
`langchain_core` is importable, plain functions otherwise.
`SYSTEM_PROMPT` (also `SYSTEM_PROMPT.md`) enforces paper-only framing,
no profit promises, model-limit disclosure, unavailable-not-invented,
and explicit naked/unlimited/assignment flagging.

## Demo (real run on labeled synthetic data)

`python3 -m optionstrader demo` — **invented underlying "SYNTH" at
spot 100, rate 3%, volatility 20%, 30 days to expiry; not a market
quote or real trade**. Rerun 2026-12-24:

- ATM 100 call: price **2.409581**, delta 0.528569, gamma 0.069399,
  theta −0.042173/day, vega 0.11408 per vol point
- ATM 100 put: price **2.16331**, delta −0.471431 (call−put delta = 1)
- IV round-trip from the call price: **0.19999996** (input vol 0.20)
- Iron condor 90/95/105/110, premiums 0.5/1.5/1.5/0.5: net credit
  **$200**, max profit **$200**, max loss **−$300**, breakevens
  **93 / 107**, defined risk, max loss 3.0% of a stated $10,000
  account; payoff table −300 at 85–90, +200 at 95–105, −300 at 110–115
- Naked short 110 call @1.50: max profit $150, **max loss null /
  unlimited_loss true / defined_risk false**, breakeven 111.5, with
  UNLIMITED LOSS + NAKED SHORT CALL + ASSIGNMENT warnings
- Synthetic paper book (6 positions, one deliberately missing its
  premium): expiry P&L **−$40.00** and mark-to-model **+$98.78**, both
  labeled **5/6 positions** coverage; the incomplete position is
  unavailable with reason `missing field(s): premium`

These numbers describe the sample inputs only. They are not a track
record and say nothing about any real underlying.

## Testing

16 tests, `python3 -m unittest discover -s tests`, stdlib `unittest`:
Black-Scholes vs the textbook reference value (S=K=100, T=1, r=5%,
σ=20% → call 10.450583572185565, put 5.573526022256971), put-call
parity across parameter sets (incl. dividend yield), Greeks
signs/magnitudes and call−put delta = 1, expiry/zero-vol edges, IV
round-trips at three vols plus failure reporting (below/above
no-arbitrage bounds, at expiry), iron-condor max profit/loss/
breakevens, single/vertical/straddle payoffs, payoff table + builder
validation, naked short call flagged unlimited with no account
percentage, defined-risk condor + short-put note, paper positions
P&L/coverage/missing-field unavailability, every CLI path incl. exit
codes, demo synthetic/paper labeling, LangChain tools as plain
functions.

## Honest limits / gates

- **Paper only, permanently, in this codebase:** no broker/exchange
  connector, order path, account, or key handling exists. Adding any
  of that would be a separate, explicitly-approved project with its
  own risk review — it is not a configuration change here.
- European model vs American listed options (above); expiry payoff
  only — path, volatility changes and early assignment change real
  outcomes.
- Inputs are taken at face value: stale or wrong spot/premium/vol in,
  precisely computed wrong numbers out. The tool labels provenance
  (synthetic vs supplied) but cannot verify a quote.
- 100-share multiplier assumed; adjusted/non-standard contracts,
  futures options and index settlement are not modeled.

## License

MIT — see LICENSE.

## Trader layer (added 2027-01-02, Erik approved push + stepped de-risk)

Real chain-snapshot scan + forward paper journal (`options_engine.py`,
`forward_paper.py`, `config.json`, `state/`, detail in `TRADER_LAYER.md`).
Defined-risk vertical credit spreads only, paper only. Stepped de-risk
[[5,0.5],[10,0.25]] scales the max-loss cap; dd_halt_pct=null. No
historical chain backtest claimed; underlying walk-forward OOS clears bar
on underlying only; verdict at 50 forward closes.
