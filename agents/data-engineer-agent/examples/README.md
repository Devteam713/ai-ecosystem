# Examples — SYNTHETIC sample data

`synthetic_register.json` is **synthetic, generated sample data**. It is
**not Erik's data** and not any real system's pipeline records. It exists
so the demo and tests have something to compute on; every number derived
from it describes the sample only. The `_synthetic` flag and label make
the tool report `synthetic_sample: true` in coverage output.

Deliberate sample features: one pipeline with a missing owner, one job
referencing a transform absent from the catalog (`mystery_transform`),
one catalog transform used by no job, one failed run, one
unknown-status (`running`) run, breaking / non-breaking / unknown
schema changes, and freshness rows covering within-SLA, breach
(`dim_customers`), and unavailable (missing `last_updated`). The
register's `as_of` (2026-12-24T09:00:00Z) is the freshness clock, so
the demo is deterministic.

Run: `python3 -m dataeng demo`
