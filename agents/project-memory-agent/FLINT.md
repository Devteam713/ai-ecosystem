# project-memory-agent — Flint Core manifest

Role: Knowledge Systems Engineer | Department: Technology Department (CTO org) | Team: -
Data status: **LIVE** — datapack drift vs repo docs (last live run 2026-12-28T00:11:04Z)
Tools declared: _pack, advise_budget_tool, capture_tool, context_pack_tool, drift_check_tool, eval_retrieval_tool, gap_report_tool, record_lesson_tool, review_diff_tool, search_memory_tool

## Flint-level operating rules (shared core: `sandbox/flint_core/`)
- Memory: append-only JSONL via `flint_core.Memory`; secrets refused on write, never echoed.
- Tools: every tool registered in `ToolRegistry` with honest live/gated/supplied label; gated tools name exact gate and fail closed.
- Verify live: claims need a `Verifier` run with exit-code evidence; unverified is labeled NOT verified.
- Gap-fix loop: fix ungated gaps, name gated remainder; never fake closure.
- Reporting: every claim labeled LIVE / GATED (gate) / SUPPLIED / UNAVAILABLE.
- Safety: send/post/buy/submit/deploy/push/trade-live/move-money need Erik explicit approval; paper/defensive boundaries in AGENT.md unchanged.

## Honest gates for this agent
- Model: no model bound in-agent; reasoning runs through Erik's Muse (Flint) or a key Erik supplies in host env. Not faked.
- Data: live — real feed verified in fleet-live.json
- Production only: no simulations/placeholders presented as real; synthetic demos labeled synthetic.
