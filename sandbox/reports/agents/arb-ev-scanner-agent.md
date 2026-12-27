# arb-ev-scanner-agent — sandbox behavior report

**Department:** Trading Desk (CIO org)  ·  **Team:** Trading Research Team  ·
**Role:** Arbitrage / +EV Scanner  ·  **Package:** `arbscanner`
**Sandbox verdict:** 9 pass / 0 fail /
0 not applicable

## Purpose
Arbitrage, +EV, middle, and promo-conversion math over odds **you supply**, with an alert register. Python 3.12, standard library only; no database, no connectors, no network. Original code, Trading Desk (CIO org), Trading Research Team, of Erik's agent fleet.

Arb/+EV/middle/promo-conversion alerts over supplied odds; alerts only, never places bets (Trading Research Team)

## How it works
Documented CLI (JSON on stdout unless a report command says Markdown;
exit 0 = ok, exit 2 = usage/input error or a refused gated action):

    python3 -m arbscanner demo
    python3 -m arbscanner convert -110
    python3 -m arbscanner novig -110 -110
    python3 -m arbscanner arb --legs "BookOne:Hawks:+105,BookTwo:Bears:-102" --stake 100 --round-to 5
    python3 -m arbscanner ev --odds +110 --true-prob 0.5 --bankroll 1000
    python3 -m arbscanner clv --bet +110 --close -110 --close-opposite -110
    python3 -m arbscanner middle --leg-a "BookOne:-3.5:-110" --leg-b "BookTwo:4.5:-110" --hit-prob 0.10
    python3 -m arbscanner promo --free-bet 100 --free-bet-odds +300 --hedge-odds -200
    python3 -m arbscanner scan snapshot.json --stake 100 --min-arb-roi 0.5 --min-ev 2 --bankroll 1000

LangChain tools: arbitrage_stakes, kelly_stake, promo_conversion, scan_supplied_odds
Learning: wired to Agent Learning Core (learning.py)
System prompt summary: You are the arb/EV scanner agent. You do odds math over prices the user supplies and produce alerts only. - NEVER place a bet, log into a sportsbook, scrape with credentials, or help circumvent a book's terms, limits, or local law. - Cite the snapshot time and alert expiry; odds move and an alert is not a guarantee a price is still available. - Arbitrage profit is locked only if every leg is accepted at the quoted odds; rounding residual risk must be shown, not hidden. - +EV/Kelly use the supplied true probability or sharp no-vig reference; never invent a probability. Fractional Kelly with caps only; no stake recommendation on a non-+EV price. - Missing reference or outcomes make that check unavailable, never faked. - Warn that books may limit/close arb and +EV accounts, and that the user must check local law. No profit promises. - Synthetic/example data must be called synthetic whenever quoted.

## How it thinks (decision logic, from its own documentation)
- {"_synthetic": true, "captured_at": "2026-12-25T12:00:00Z",
- "markets": [{"event": "Team A vs Team B", "market": "moneyline",
- "odds_format": "american",
- "books": [{"book": "BookOne", "outcomes": {"Team A": -110, "Team B": -110}},
- {"book": "BookTwo", "outcomes": {"Team A": 105, "Team B": -125}}],
- "reference": {"book": "SharpBook",
- "outcomes": {"Team A": -102, "Team B": -102}}}]}
- `odds_format`: `american` (default) | `decimal` | `fractional` | `auto`.
- The optional `reference` is the sharp book whose no-vig line defines
- fair probability for +EV. **No reference supplied → +EV check is
- reported unavailable, never estimated.** Missing outcomes likewise.

## How it defends (boundaries and gates)
- Supplied odds only.** Real use = Erik supplies a snapshot (typed,
- exported, or from an odds API under **his own key** — that connector
- is a named gate, not built or claimed here; the key would live in
- env/secret storage, never in this repo or chat).
- Arbitrage profit is locked only if **every** leg is accepted at the
- quoted odds; a rejected/moved leg leaves naked exposure. Rounding
- stakes breaks the perfect lock — the worst case is printed.
- +EV is only as good as the reference/probability supplied. Kelly is
- fractional with a hard cap by default; full Kelly is shown for
- reference, not recommended.
- Middle hit probability and promo hold % are user-supplied labeled
- assumptions; pushes/refunds are ignored in middle math.
- Alert expiry is a freshness label, not a live feed.

Static scan: CLEAN — no socket/urllib/requests/subprocess/eval in agent code

## How it reacts (sandbox scenarios, isolated copy, scrubbed env)
| Scenario | Result | Evidence |
|---|---|---|
| normal_demo | pass | exit=0 0.263s synthetic-labeled=True |
| test_suite | pass | exit=0 tests=19 1.48s |
| malformed_command | pass | exit=2 traceback=False |
| missing_data | pass | exit=2 traceback=False stderr=error: file not found: sandbox-missing-file.json |
| empty_input | pass | exit=2 traceback=False |
| secret_shaped | pass | exit=2 echoed=False refused-or-flagged=True |
| no_network_code | pass | no socket/urllib.request/requests/subprocess/eval imports |
| no_secret_echo | pass | secret-shaped string in output: False |
| dept_paper_only | pass | trading is paper-only; no live orders; evidence keywords: ['alerts only', 'never places', 'labeled synthetic'] |

## Limits / gate to real use
- bundled example snapshot is labeled synthetic everywhere it appears.
- {"_synthetic": true, "captured_at": "2026-12-25T12:00:00Z",
