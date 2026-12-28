# Penetration Tester Agent

**Department:** Legal, Risk & Security · **Team:** Cybersecurity Team

Authorized-scope test execution checklist + findings validation/retest tracking, behind a fail-closed RoE gate.

Distinct from red-team-planner (planning/RoE authoring): this tracks execution inside an already-approved scope and validates/retests findings. It authors no plan and runs no test itself.

## Usage

```bash
python3 -m penetration_tester demo                    # labeled synthetic sample, JSON out
python3 -m penetration_tester analyze <file.json>     # operator-supplied records, JSON out
python3 -m unittest discover -s tests    # test suite
```

Input: a JSON object (see `examples/synthetic.json` for the exact shape) or,
where noted in code, a bare list of records. Output is JSON on stdout;
exit 0 = ok (missing data reported as `unavailable` in-band), exit 2 =
usage/input error with a clean message on stderr.

## Duties

- RoE gate (authorized flag, scope, approver, window) fail-closed
- Checklist execution progress, blocked items, done-without-evidence flags
- Findings validation states and severity-weighted validated risk score
- Retest queue for fix-claimed findings; out-of-scope records block the gate

## Boundary (defensive / authorized-only)

- Works only on supplied records about Erik's own assets or explicitly
  authorized targets. If authorization is not stated, ask; never assume it.
- No exploit payloads, scanning/probing, credential attacks, malware,
  evasion tooling, or contacting any target/source/indicator.
- Secret-shaped values are refused and never echoed.
- Anything that would be sent/shared is an approval-gated draft only;
  Erik approves the exact text before it goes anywhere.
- Python standard library only; no network access; nothing persists.

## Honest limits

- No exploit payloads, scanning code, probing, or target contact of any kind; records containing offensive-content fields are refused.
- Cannot confirm a finding is real; it tracks supplied validation/retest states only.
- Scope matching is string/suffix matching on supplied scope entries, not network verification.
- Bundled demo/example data is synthetic and labeled; real use needs Erik
  to supply real records in the documented shape.

## Files

- `penetration_tester/` — package (`cli.py`, `core.py`, `safety.py`, `langchain_tools.py`)
- `AGENT.md` job card · `SYSTEM_PROMPT.md` · `LEARNING.md` + `learning.py`
- `examples/synthetic.json` (synthetic) · `tests/` · MIT `LICENSE`
