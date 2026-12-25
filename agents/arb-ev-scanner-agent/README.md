# Arb/EV Scanner Agent

Arbitrage, +EV, middle, and promo-conversion math over odds **you
supply**, with an alert register. Python 3.12, standard library only;
no database, no connectors, no network. Original code, Trading Desk
(CIO org), Trading Research Team, of Erik's agent fleet.

**Alerts only — hard boundary.** This agent never places a bet, never
logs into a sportsbook, never scrapes with credentials, and never helps
circumvent a book's terms, limits, or local law. It does arithmetic on
a supplied odds snapshot and tells you what it found, when the snapshot
was taken, and when the alert expires. **Check your local law and each
book's terms before acting; sportsbooks may limit or close accounts
that arbitrage or chase +EV.** Odds move: an alert is not a guarantee
any price is still available. Nothing here is a profit promise. The
bundled example snapshot is labeled synthetic everywhere it appears.

## What it does

- **Odds math** — American / decimal / fractional conversion, implied
  probability, no-vig fair odds (proportional method), overround.
- **Arbitrage** — two- and three-way detection from best prices across
  supplied books, equal-payout stake sizing, ROI, and practical-stake
  rounding with the residual worst case shown, not hidden.
- **+EV** — expected value vs a sharp book's no-vig reference (or a
  supplied true probability), Kelly and capped fractional-Kelly sizing,
  closing-line-value (CLV) tracker math.
- **Middles** — opposing spread/total legs, equal-payout sizing, EV and
  breakeven hit probability from a **user-supplied** hit rate.
- **Promo conversion** — free/bonus-bet hedge sizing and conversion %,
  deposit-match wagering cost with a labeled hold assumption.
- **Alerts** — scan a snapshot JSON against arb-ROI / EV thresholds;
  every alert carries the snapshot time and an expiry (default 15 min).

## Quick start

```bash
cd ~/workspace/arb-ev-scanner-agent
python3 -m arbscanner demo                    # labeled synthetic snapshot
python3 -m arbscanner convert -110
python3 -m arbscanner novig -110 -110
python3 -m arbscanner arb --legs "BookOne:Hawks:+105,BookTwo:Bears:-102" --stake 100 --round-to 5
python3 -m arbscanner ev --odds +110 --true-prob 0.5 --bankroll 1000
python3 -m arbscanner clv --bet +110 --close -110 --close-opposite -110
python3 -m arbscanner middle --leg-a "BookOne:-3.5:-110" --leg-b "BookTwo:4.5:-110" --hit-prob 0.10
python3 -m arbscanner promo --free-bet 100 --free-bet-odds +300 --hedge-odds -200
python3 -m arbscanner scan snapshot.json --stake 100 --min-arb-roi 0.5 --min-ev 2 --bankroll 1000
python3 -m unittest discover -s tests -v      # 19 tests
```

JSON on stdout. Exit codes: **0** ok (unavailable checks reported
in-band), **2** usage/input error (no traceback; secret-shaped input
refused without echo).

## Snapshot schema (supplied odds)

```json
{"_synthetic": true, "captured_at": "2026-12-25T12:00:00Z",
 "markets": [{"event": "Team A vs Team B", "market": "moneyline",
   "odds_format": "american",
   "books": [{"book": "BookOne", "outcomes": {"Team A": -110, "Team B": -110}},
             {"book": "BookTwo", "outcomes": {"Team A": 105, "Team B": -125}}],
   "reference": {"book": "SharpBook",
                 "outcomes": {"Team A": -102, "Team B": -102}}}]}
```

`odds_format`: `american` (default) | `decimal` | `fractional` | `auto`.
The optional `reference` is the sharp book whose no-vig line defines
fair probability for +EV. **No reference supplied → +EV check is
reported unavailable, never estimated.** Missing outcomes likewise.

## Architecture

```
snapshot JSON ─▶ scanner.py  best prices, arb + +EV alert register,
                             thresholds, expiry, legal note
odds.py         conversions, no-vig, arbitrage, EV/Kelly/CLV,
                middles, promo conversion (pure arithmetic)
cli.py          argparse subcommands, exit-code contract
langchain_tools.py  4 tools (plain functions if langchain_core absent)
learning.py     Agent Learning Core feedback hook (see LEARNING.md)
```

## Honest limits / gate to real use

- **Supplied odds only.** Real use = Erik supplies a snapshot (typed,
  exported, or from an odds API under **his own key** — that connector
  is a named gate, not built or claimed here; the key would live in
  env/secret storage, never in this repo or chat).
- Arbitrage profit is locked only if **every** leg is accepted at the
  quoted odds; a rejected/moved leg leaves naked exposure. Rounding
  stakes breaks the perfect lock — the worst case is printed.
- +EV is only as good as the reference/probability supplied. Kelly is
  fractional with a hard cap by default; full Kelly is shown for
  reference, not recommended.
- Middle hit probability and promo hold % are user-supplied labeled
  assumptions; pushes/refunds are ignored in middle math.
- Alert expiry is a freshness label, not a live feed.

## Learning

Wired to Agent Learning Core via `learning.py` + `LEARNING.md`:
feedback-driven adaptation, **not** ML. See `AGENT.md` for its job,
boundaries, and handoffs.
