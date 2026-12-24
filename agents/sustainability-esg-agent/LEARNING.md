# Continuous Learning — sustainability-esg-agent

This agent is wired into the fleet learning loop (Agent Learning Core,
`agents/agent-learning-core/` in Devteam713/ai-ecosystem; see
`~/workspace/agent-learning-core/INTEGRATION.md`).

- Record every significant task outcome: `python3 learning.py "<task>" success|fail|partial [feedback -1..1]`
  or `from learning import record_feedback` in code.
- Set `LEARNCORE_HOME` to the fleet-state home to log into learncore;
  without learncore importable it falls back to `.learning/experiences.jsonl`.
- Experiences feed lesson extraction, bounded parameter/rule adaptation
  with audit trail, drift detection, and curriculum practice scheduling.
- Honest label: feedback-driven adaptation, NOT ML/neural training.
- Local fallback state: `.learning/experiences.jsonl` (runtime, not shipped in the zip).
