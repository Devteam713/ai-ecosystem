# Continuous Learning - desk-sentiment-agent

This agent is wired into the fleet learning loop (Agent Learning Core, `agents/agent-learning-core/` in Devteam713/ai-ecosystem).

- Record every significant task outcome: `python3 learning.py "<task>" success|fail|partial [feedback -1..1]` or `from learning import record_feedback` in code.
- With `LEARNCORE_HOME` set to the learncore fleet-state dir and learncore importable, experiences go straight to fleet-state; otherwise they append to local `.learning/experiences.jsonl` (git-ignored runtime) for ingestion.
- Experiences feed lesson extraction, bounded parameter/rule adaptation with audit trail, drift detection, and curriculum practice scheduling.
- Honest label: feedback-driven adaptation, NOT ML/neural training. Improvement comes from recorded outcomes + lessons applied, measured in before/after reports with no-control-group caveat.
- Build-time verification was the local test suite + synthetic demo; no fleet-state experience was recorded by the build (agent not pushed/indexed yet).
