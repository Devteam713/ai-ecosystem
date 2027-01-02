# Tool-Output Boundary Guard (installed 2027-01-02, Erik approved)

Wraps log/email/ticket/web tool text in `[BEGIN_UNTRUSTED_DATA]…[END_UNTRUSTED_DATA]`
markers with a do-not-follow note; original text stays readable inside.
Instruction-shaped patterns are flagged in the header, not removed.
Boundary markers inside the payload are neutralized so outsider text
cannot close the wrapper early.

Usage: `from guard import wrap; wrap(text, kind="log", source="okta")`
or `echo "$text" | python3 guard.py log`.

Tests: `python3 test_guard.py` — 11/11 synthetic fixtures
(Okta log-field / Kong header patterns, email/ticket/web injection,
marker breakout, exfil request, 4 clean controls).

Installed beside the skill provenance gate
(`sandbox/skill-provenance-gate/`): provenance gate checks code/skills
before install; this guard wraps runtime tool output as untrusted data.
See WIRING.md for fleet wiring points. Pattern coverage only — not
proof injection is impossible (paraphrase/multilingual/encoded/image
payloads uncovered).
