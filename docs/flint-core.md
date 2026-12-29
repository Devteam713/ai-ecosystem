# Flint Core — fleet upgrade 2026-12-29

Erik order: upgrade 158 fleet to Flint-level (memory, tools, verify live,
fix gaps, honest gated labels, production only).

Shared core `sandbox/flint_core/` (stdlib, tests 5/5): Memory (JSONL,
secret-refusing), ToolRegistry (live/gated/supplied, fail-closed),
Verifier (evidence or NOT verified), GapFixLoop (fix ungated, gate rest),
Report (honest labels), SafetyGate (approval for outward actions).

Wired: 158/158 agents each with `agents/<name>/FLINT.md`
manifest naming role, tools, data status, exact gate, model gate.
Counts unchanged honest: 66 live / 28 gated /
64 supplied. Biggest unlock: Stripe re-login (7 agents).

Honest limit: core does not give agents a model, keys, or tools they lack.
Those remain named gates per agent. No fake capabilities.
