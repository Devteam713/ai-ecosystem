# Examples — SYNTHETIC sample data

Every file in this directory is **synthetic, generated sample data**.
Targets are `.example` hosts, tickets are `SYNTH-*`, and no real
engagement, authorization, or target is described. Every verdict derived
from them describes the sample only.

- `synthetic_engagement_blocked.json` — gate-blocked demo: one expired
  authorization, one target with no authorization at all, no named
  approver, empty stop conditions, an unknown technique id, and a planned
  timeline entry outside the RoE window.
- `synthetic_engagement_ready.json` — gate-passing demo: named approver,
  two valid authorizations, complete RoE, three valid detection-test
  selections, deconfliction entry in the timeline.

Run: `python3 -m redteam_planner demo` (fixed as-of 2026-12-24 so the
synthetic expiry verdicts are stable).
