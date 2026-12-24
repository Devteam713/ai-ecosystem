# Continuous Learning — risk-manager-trading-agent

This agent is wired into the fleet learning loop (Agent Learning Core,
`agents/agent-learning-core/` in Devteam713/ai-ecosystem).

- Record every significant task outcome: `python3 learning.py "<task>" success|fail|partial [feedback -1..1]`
  or `from learning import record_feedback` in code.
- With `LEARNCORE_HOME` set to the learncore fleet-state dir and learncore
  importable, experiences go straight to fleet-state; otherwise they append
  to local `.learning/experiences.jsonl` (git-ignored runtime) for ingestion.
- Experiences feed lesson extraction (failures/low feedback become datapack
  lessons), bounded parameter/rule adaptation with audit trail, drift
  detection, and curriculum practice scheduling.
- Honest label: feedback-driven adaptation, NOT ML/neural training.
  Improvement comes from recorded outcomes + lessons applied, measured in
  before/after reports with no-control-group caveat.
- Initial training experience (full test suite as practice) was recorded in
  learncore fleet-state at build time; fleet-state stays local, never in
  the repo/zip.
