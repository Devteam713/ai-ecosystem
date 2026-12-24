# Continuous Learning — network-defense-agent

This agent is wired into the fleet learning loop (Agent Learning Core,
`~/workspace/agent-learning-core/`).

- Record every significant task outcome: `python3 learning.py "<task>" success|fail|partial [feedback -1..1]`
  or `from learning import record_feedback` in code.
- Experiences feed lesson extraction (failures/low feedback become datapack
  lessons), bounded parameter/rule adaptation with audit trail, drift
  detection, and curriculum practice scheduling.
- Honest label: feedback-driven adaptation, NOT ML/neural training.
  Improvement comes from recorded outcomes + lessons applied, measured in
  before/after reports with no-control-group caveat.
- Local fallback state: `.learning/experiences.jsonl` (git-ignored runtime).
