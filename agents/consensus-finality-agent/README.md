# Consensus + Finality Agent

Proof-of-work arithmetic, stake-weighted validator selection
simulation, 2/3 finality quorum, heaviest-chain fork choice, and
slashing conditions — over parameters **you supply**. Python 3.12,
standard library only. Original code, Trading Desk (CIO org),
Crypto Algorithms Team, of Erik's agent fleet.

## What it does

- **PoW** — difficulty ↔ target, expected hashes per block
  (`2^256 / (target + 1)`), hashrate → expected time-to-block, and
  Bitcoin-style retarget with the 4× clamp. Formulas stated in
  every output; block-time expectation is labeled as an expectation
  of a geometric process, not a schedule.
- **PoS selection** — exact stake-weighted probabilities, plus a
  **deterministic seeded simulation labeled synthetic**: it
  demonstrates stake weighting, it is not any real chain's proposer
  schedule (real systems use VRFs/RANDAO/committee shuffles).
- **Finality quorum** — `floor(2W/3) + 1`, faulty-weight tolerance,
  quorum-overlap weight (the safety argument), finalized check
  against supplied attested weight.
- **Fork choice** — heaviest chain by accumulated weight, not length
  alone; ties reported as ties, never broken by invention.
- **Slashing conditions** — double-signing, surround voting,
  nothing-at-stake, inactivity (usually not slashing), with the
  caveat that exact penalties are protocol-specific.

## Quick start

```bash
cd agents/consensus-finality-agent
python3 -m consensus demo
python3 -m consensus target --difficulty 1000000
python3 -m consensus time-to-block --difficulty 1000000 --hashrate 1e12
python3 -m consensus retarget --difficulty 1000000 --actual-timespan 1008000 --target-timespan 1209600
python3 -m consensus quorum --total-weight 128 --attested-weight 90
python3 -m consensus pos examples/synthetic_validators.json --slots 20
python3 -m consensus slashing
python3 -m unittest discover -s tests -v
```

JSON on stdout. Exit codes: **0** ok, **2** usage/input error (no
traceback; secret-shaped input refused without echo).

## Architecture

```
pow.py        target/difficulty/expected hashes/time/retarget
pos.py        stake-weighted probabilities, seeded simulation, slashing
finality.py   2/3 quorum, heaviest-chain fork choice
guard.py      secret-shaped input refusal (no echo), JSON loading
cli.py        argparse subcommands, exit-code contract
langchain_tools.py  7 tools (plain functions if langchain_core absent)
learning.py     Agent Learning Core feedback hook (see LEARNING.md)
```

## Honest limits / gate to real use

- No live chain data is fetched; difficulty/hashrate/stakes are only
  as good as what is supplied. Missing parameters are
  `unavailable`, never estimated.
- The PoS simulation is synthetic and seeded for reproducibility —
  real proposer selection is protocol-specific and unpredictable by
  design.
- Demo validators/chains are synthetic and labeled.

## Learning

Wired to Agent Learning Core via `learning.py` + `LEARNING.md`:
feedback-driven adaptation, **not** ML. See `AGENT.md` for its job,
boundaries, and handoffs.
