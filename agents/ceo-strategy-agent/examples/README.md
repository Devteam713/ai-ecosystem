# Examples — SYNTHETIC sample data

`synthetic_strategy.json` is **synthetic, hand-written sample data** for a
fictional "Synthetic Example Co". It is **not Erik's data** and not any
real company's records. It exists so the demo and tests have something to
compute on; every number derived from it describes the sample only. The
store's `meta.synthetic: true` and label make every output carry the
synthetic warning. It deliberately includes gaps (a key result with no
current value, an initiative with no cost, an option missing a score, a
SWOT item with no impact rating) so the unavailable paths are exercised.

Run: `python3 -m ceostrategy demo`
