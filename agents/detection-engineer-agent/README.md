# Detection Engineer Agent (`detection-engineer-agent`)

**Department:** Legal, Risk & Security · **Team:** Cybersecurity Team · **Role:** Detection Engineer

Detection rule lifecycle, coverage-gap analysis, and test-evidence review for supplied rules — distinct from SOC triage/alert handling (threat-detection) and from hunting. It answers: is this rule owned, tested with evidence, current, noisy, and what expected technique/data-source coverage is actually in production?

Defensive/authorized-only, supplied files only, Python 3 stdlib only, no network.
Missing data is `unavailable`, never invented. Secret-shaped values are refused
and never echoed (including argv). All actions are approval-gated: this agent
recommends/drafts, Erik approves exact changes before anything happens.

## Usage

```bash
python3 -m detection_engineer demo                          # labeled synthetic sample, JSON
python3 -m detection_engineer analyze path/to/file.json     # supplied file, JSON
python3 -m detection_engineer analyze path/to/file.json --as-of 2026-12-27
python3 -m unittest discover -s tests -v
```

Exit codes: 0 ok (unavailable items reported in-band), 2 usage/input error
with clean `error: ...` on stderr, no traceback, no secret echo.

## Input schema (supplied JSON)

```json
{"as_of":"2026-12-27","expected_techniques":["T1059.001"],"expected_data_sources":["powershell"],"rules":[{"id":"DET-001","name":"...","status":"draft|testing|production|deprecated|disabled","severity":"high","techniques":["T1059.001"],"data_sources":["powershell"],"owner":"team","last_tested":"2026-12-01","test_result":"pass|fail","test_evidence":"record id/link label","false_positive_rate":0.05,"alert_volume_30d":40}]}
```

Gate to real use: Erik supplies a real export in this schema from his own/
authorized systems. Bundled example data is synthetic and labeled.

## Boundaries

- Never: No SOC triage, no alert disposition, no rule deployment/tuning/disabling, no scanning, probing, exploit or evasion content, and no testing against any target — test evidence is supplied by Erik/authorized testers and reviewed here.
- Hand off: threat-detection (SOC triage), threat-hunting-agent (hypothesis hunts), forensics-agent (incident evidence), Erik for deploy/tune approval.
- LangChain tools: `analyze_rules`, `coverage_gaps`, `rule_health` (see `detection_engineer/langchain_tools.py`, `SYSTEM_PROMPT.md`).
- Learning: `learning.py` + `LEARNING.md` (feedback-driven adaptation, not ML).

## Honest limits

Output reflects supplied metadata only and inherits its errors; scores are
prioritization aids with stated basis, not proof. See `limits` in JSON output
and `AGENT.md`.
