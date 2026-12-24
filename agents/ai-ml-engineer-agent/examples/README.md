# Examples — SYNTHETIC sample data

`synthetic_registry.json` is **synthetic, generated sample data**
(deterministic, seed 42 for the drift samples). It is **not Erik's
data** and not any real system's model records. It exists so the demo
and tests have something to compute on; every number derived from it
describes the sample only. The `_synthetic` flag and label make the
tool report `synthetic_sample: true` in coverage output.

Deliberate sample features: one incomplete draft model (no metrics /
dataset_ref), an eval run on an older holdout so accuracy comparison
carries a cross-dataset warning, an unknown-direction metric
(`custom_score`, best run unavailable until direction is given), one
gate-ready deployment with a named approver and one blocked deployment
(failing `rollback_plan`, missing expected item, no approver), drift
features covering significant shift / stable / bin-shares / too-few-
samples-unavailable.

Run: `python3 -m mleng demo`
