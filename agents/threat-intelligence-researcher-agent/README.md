# Threat Intelligence Researcher Agent

**Department:** Legal, Risk & Security · **Team:** Cybersecurity Team

Source evaluation (Admiralty reliability x credibility) and actor/TTP research briefs from supplied sources, with corroboration-based confidence.

Distinct from threat-intelligence (IOC register/lifecycle/expiry): this holds no IOC register; it grades sources and builds actor/TTP briefs from supplied material.

## Usage

```bash
python3 -m ti_researcher demo                    # labeled synthetic sample, JSON out
python3 -m ti_researcher analyze <file.json>     # operator-supplied records, JSON out
python3 -m unittest discover -s tests    # test suite
```

Input: a JSON object (see `examples/synthetic.json` for the exact shape) or,
where noted in code, a bare list of records. Output is JSON on stdout;
exit 0 = ok (missing data reported as `unavailable` in-band), exit 2 =
usage/input error with a clean message on stderr.

## Duties

- Admiralty grading A-F x 1-6 with numeric score; F/6 = cannot be judged (unavailable)
- Claim corroboration across independent supplied sources
- Confidence per actor/TTP claim from source quality + corroboration count
- Gap list: single-source claims and ungraded sources; approval-gated brief draft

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

- Researches supplied sources only; fetches no feeds and contacts no source or actor.
- Grades inherit the supplied reliability/credibility labels; it cannot verify a source itself.
- Confidence is a stated heuristic over supplied grades, not attribution.
- Bundled demo/example data is synthetic and labeled; real use needs Erik
  to supply real records in the documented shape.

## Files

- `ti_researcher/` — package (`cli.py`, `core.py`, `safety.py`, `langchain_tools.py`)
- `AGENT.md` job card · `SYSTEM_PROMPT.md` · `LEARNING.md` + `learning.py`
- `examples/synthetic.json` (synthetic) · `tests/` · MIT `LICENSE`
