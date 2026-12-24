# Examples — SYNTHETIC sample data

Every file here is **synthetic, generated sample data**. `DV-*` case ids,
`SYNTH-AUTH-*` authorization references, scopes, and results are invented.
They are **not Erik's data** and not any real system's posture. Every
number derived from them describes the sample only.

- `synthetic_cases.json` — 8 rows: 7 valid purple-team test cases across
  initial-access/execution/persistence/exfiltration/impact/C2, plus
  `DV-008` with **no authorization reference** (refused demo) and `DV-006`
  left untested (unavailable, not covered).
- `synthetic_results.json` — supplied observed results: detected /
  partial / missed, a superseded miss then detected retest (`DV-004`,
  latest wins), a detected result with no time-to-detect (unavailable
  demo), and one result for an unknown case (`DV-999`, unmatched demo).

Run: `python3 -m detection_validation demo` (fixed as-of 2026-12-24 so
the synthetic schedule numbers are stable).
