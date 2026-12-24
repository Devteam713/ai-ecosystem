# Examples — SYNTHETIC sample data

The built-in seed catalog is planning knowledge (technique, tactic,
prerequisites, expected detections, safety notes — no exploitation
instructions). Every file in this directory is **synthetic sample
data**: an invented stack profile, an invented detected-technique list,
and one invented operator scenario. They are **not Erik's stack or
coverage**; every number derived from them describes the sample only.

- `synthetic_library.json` — one operator-format scenario (`SYNTH-001`)
  merged with the 18 built-in seeds.
- `synthetic_stack_profile.json` — platform weights (windows 0.9,
  email 1.0, …) for relevance scoring.
- `synthetic_detected.json` — 5 "detected" techniques for gap analysis.

Run: `python3 -m adversary_library demo`.
