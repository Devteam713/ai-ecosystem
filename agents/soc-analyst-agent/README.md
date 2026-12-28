# SOC Analyst Agent

**Department:** Legal, Risk & Security · **Team:** Cybersecurity Team

Shift alert triage queue with priority scoring, SLA tracking, escalation recommendations, and handover drafts.

Distinct from threat-detection SOC manager (detection rules/IOC management): this works the human shift queue over supplied alerts; it creates no rules and manages no IOCs.

## Usage

```bash
python3 -m soc_analyst demo                    # labeled synthetic sample, JSON out
python3 -m soc_analyst analyze <file.json>     # operator-supplied records, JSON out
python3 -m unittest discover -s tests    # test suite
```

Input: a JSON object (see `examples/synthetic.json` for the exact shape) or,
where noted in code, a bare list of records. Output is JSON on stdout;
exit 0 = ok (missing data reported as `unavailable` in-band), exit 2 =
usage/input error with a clean message on stderr.

## Duties

- Priority score: severity + asset criticality + confidence + SLA urgency
- SLA state per alert (within / at-risk / breached) from supplied timestamps
- Escalation recommendations with stated reasons
- Shift handover draft: open, breached, unassigned, top of queue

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

- Analyzes supplied alert records only; cannot verify an alert is a true positive.
- SLA defaults by severity apply only when sla_minutes is not supplied, and are labeled in output.
- Sends no notifications or pages; escalation/handover are drafts for Erik's approval.
- Bundled demo/example data is synthetic and labeled; real use needs Erik
  to supply real records in the documented shape.

## Files

- `soc_analyst/` — package (`cli.py`, `core.py`, `safety.py`, `langchain_tools.py`)
- `AGENT.md` job card · `SYSTEM_PROMPT.md` · `LEARNING.md` + `learning.py`
- `examples/synthetic.json` (synthetic) · `tests/` · MIT `LICENSE`
