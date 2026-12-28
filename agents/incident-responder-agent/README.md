# Incident Responder Agent

**Department:** Legal, Risk & Security · **Team:** Cybersecurity Team

Containment/eradication/recovery playbook step execution tracking: phase gates, dependencies, blocked/overdue steps, disruptive-step approvals, closure readiness.

Distinct from incident-response (case register/evidence chain): this tracks playbook step execution only and executes no response action itself.

## Usage

```bash
python3 -m incident_responder demo                    # labeled synthetic sample, JSON out
python3 -m incident_responder analyze <file.json>     # operator-supplied records, JSON out
python3 -m unittest discover -s tests    # test suite
```

Input: a JSON object (see `examples/synthetic.json` for the exact shape) or,
where noted in code, a bare list of records. Output is JSON on stdout;
exit 0 = ok (missing data reported as `unavailable` in-band), exit 2 =
usage/input error with a clean message on stderr.

## Duties

- Phase progress containment -> eradication -> recovery with phase-gate violation flags
- Dependency-aware next executable steps; unknown dependencies flagged
- Blocked and overdue step lists with owners
- Disruptive steps (isolate/wipe/shutdown/...) require recorded approval; closure readiness verdict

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

- Tracks supplied step records only; performs no containment, eradication, or recovery action.
- Cannot verify a step was actually done well; evidence quality is the responder's/operator's call.
- Incident metadata is echoed as supplied or unavailable, never invented.
- Bundled demo/example data is synthetic and labeled; real use needs Erik
  to supply real records in the documented shape.

## Files

- `incident_responder/` — package (`cli.py`, `core.py`, `safety.py`, `langchain_tools.py`)
- `AGENT.md` job card · `SYSTEM_PROMPT.md` · `LEARNING.md` + `learning.py`
- `examples/synthetic.json` (synthetic) · `tests/` · MIT `LICENSE`
