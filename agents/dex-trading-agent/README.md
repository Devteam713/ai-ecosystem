# DEX Trading Agent

AMM quotes and a **paper-first** DEX trading engine over pool/token data
**you supply**. Python 3.12, standard library only. Original code,
Trading Desk (CIO org), Trading Research Team, of Erik's agent fleet.

**Paper only — hard boundary.** This agent never signs or sends a
transaction, never takes a seed phrase or private key (secret-shaped
input is refused without echo), and contains no signing path at all.
Live trading, if ever, requires all three gates: Erik's own wallet
(keys never enter this agent), explicit approval per trade, and
**50 closed paper trades** first. The bundled demo token/pool is
labeled synthetic everywhere it appears. Nothing here is financial
advice or a profit promise; DEX tokens can go to zero, and a honeypot
cannot be sold at any price.

## What it does

- **AMM math** — constant-product `x*y=k` exact-in quotes (amount out,
  spot vs execution price, price impact, LP fee, min-received under a
  slippage tolerance), exact-out sizing, multi-hop route quotes and
  route comparison from supplied pool reserves. Fee tiers 0.01%–1%.
- **Risk gate (fail-closed)** — honeypot sell-check, mint/freeze
  authority revoked, LP locked/burned, liquidity floor ($25k), pool-age
  floor (24h), buy/sell tax caps, price-impact cap. **Missing safety
  data refuses the trade, never assumes safe.** Concentration and
  wash-volume heuristics are flags, labeled as heuristics.
- **Paper engine** — paper wallet, fills at the AMM-quoted price with
  slippage + labeled gas estimate, positions/P&L, mechanical exits
  (stop −20%, take-profit +40%, trailing 35%), per-trade cap (5% of
  equity), daily-loss lockout (5%).
- **Live gate** — `gate` reports closed paper trades vs the 50 required;
  the unsigned-intent builder refuses until the paper gate is met and
  even then only describes an intent for Erik to sign in his own wallet.
- **DexScreener adapter (optional, off by default)** — parses a supplied
  public payload, or fetches one only on an explicit `--live` flag
  (public API, no key, fails closed). Contract safety facts are not in
  that payload, so they stay missing and the risk gate refuses until
  Erik supplies them.

## Quick start

```bash
cd ~/workspace/dex-trading-agent
python3 -m dextrader demo
python3 -m dextrader quote --reserve-in 125000 --reserve-out 1250000 --amount-in 50
python3 -m dextrader exact-out --reserve-in 125000 --reserve-out 1250000 --amount-out 500
python3 -m dextrader risk examples/synthetic_pool.json   # token object file
python3 -m dextrader buy examples/synthetic_pool.json --amount-usd 50 --state paper.json
python3 -m dextrader exits prices.json --state paper.json
python3 -m dextrader report --state paper.json
python3 -m dextrader gate --state paper.json
python3 -m unittest discover -s tests -v      # 21 tests
```

JSON on stdout, every output carries `paper_only: true, signed: false,
sent: false`. Exit codes: **0** ok (refusals reported in-band),
**2** usage/input error (no traceback; secret-shaped input refused
without echo).

## Supplied-data schema

```json
{"token": {"symbol": "DEMO", "price_usd": 0.1, "liquidity_usd": 250000,
           "age_hours": 720, "sell_check_passed": true,
           "mint_authority_revoked": true,
           "freeze_authority_revoked": true,
           "lp_locked_or_burned": true, "top_holder_percent": 8,
           "volume_24h_usd": 40000},
 "pool": {"reserve_in": 125000, "reserve_out": 1250000, "fee": 0.003,
          "slippage_tolerance": 0.005}}
```

Pool reserves are in USD-in / token-out terms as supplied. Required
safety fields: `liquidity_usd`, `age_hours`, `sell_check_passed`,
`mint_authority_revoked`, `freeze_authority_revoked`,
`lp_locked_or_burned` — any missing one refuses.

## Architecture

```
amm.py          x*y=k quotes, exact-out, routes (pure arithmetic)
risk.py         fail-closed token/pool gate, honeypot refusal
paper.py        paper wallet/fills/exits/caps/lockout, live gate
dexscreener.py  optional public-data adapter, off by default
cli.py          argparse subcommands, exit-code contract
langchain_tools.py  4 tools (plain functions if langchain_core absent)
learning.py     Agent Learning Core feedback hook (see LEARNING.md)
```

## Honest limits / gate to real use

- **Paper only.** No signing code exists to enable; live is a separate
  Erik-approved step in his own wallet after 50 closed paper trades.
- Quotes are only as good as the reserves supplied; real pools move,
  MEV/sandwich risk is not modeled, gas is a labeled estimate.
- The risk gate checks supplied facts — it cannot verify them on-chain.
  Passing is not a safety guarantee.
- DexScreener data alone never passes the gate (no contract facts).

## Learning

Wired to Agent Learning Core via `learning.py` + `LEARNING.md`:
feedback-driven adaptation, **not** ML. See `AGENT.md` for its job,
boundaries, and handoffs.
