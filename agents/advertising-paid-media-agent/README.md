# Advertising / Paid Media Agent

**Paid-media performance analysis from supplied campaign metrics: CTR, CPC, CPA, conversion rate, and ROAS per campaign/channel, waste flags, and approval-gated budget-shift recommendations.**

Distinct from marketing-agent (channel CAC/ROAS allocation model and funnel) and traffic-agent (organic sessions/UTM): this agent audits paid campaign efficiency line by line. It spends nothing, posts nothing, and touches no ad account.

Coverage is reported first; every missing field is **unavailable**, never
invented. Python 3 standard library only; no database, no connectors, no
network.

## Hard boundary

Supplied metrics only; never spends, posts, launches, pauses, or edits any campaign, and never logs into an ad account. Every recommendation is an approval-gated draft. Approval-gated: recommends/drafts only; Erik approves
before any change, send, spend, or enforcement. Secret-shaped values
refused, never echoed; missing data is unavailable, never invented.

The gate to real numbers is explicit: **Erik supplies campaign metric exports (JSON `{"campaigns": [...]}`) from his own ad accounts.** The bundled
example data is labeled synthetic everywhere it appears and is not
Erik's data.

## Quick start

```bash
cd ~/workspace/advertising-paid-media-agent
python3 -m advertising_paid_media demo
python3 -m advertising_paid_media analyze examples/synthetic.json --as-of 2026-12-27
python3 -m unittest discover -s tests -v
```

JSON on stdout. Exit codes: **0** ok (unavailable reported in-band),
**2** usage/input error with a clean `error: ...` on stderr. Secret-shaped
arguments are refused before parsing and never echoed.

## Decision rules

- **CTR** = clicks/impressions, **CPC** = spend/clicks, **CPA** = spend/conversions, **conversion rate** = conversions/clicks, **ROAS** = revenue/spend — each only when its inputs are supplied and denominator nonzero, else unavailable.
- **Waste flags:** spend >= 100 with zero conversions supplied; CTR under 0.5% with >= 10000 impressions; ROAS under 1.0 when revenue supplied. Thresholds stated in basis.
- **Channel rollup:** spend, conversions, blended CPA and ROAS (rated campaigns only, denominators shown).
- **Priority:** waste-flagged spend scaled, so largest wasteful spend queues first for an approval-gated decision.
- Duplicate ids are skipped and counted; secret-shaped rows are refused
  by category only.

## Honest limits

- Arithmetic on supplied metrics only; it cannot verify platform reporting, attribution, or incrementality.
- ROAS uses supplied revenue attribution as-is; it is not profit and not a guarantee of future performance.
- No persistence, notifications, or ticketing: file in, JSON out.

## Learning

Wired to the Agent Learning Core pattern: see `LEARNING.md`.
`python3 learning.py "<task>" success|fail|partial [feedback -1..1]`
records outcomes (feedback-driven adaptation, not ML training).

MIT licensed. Original code, no vendor branding, no secrets.
