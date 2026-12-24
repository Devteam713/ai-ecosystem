# agent-learning-core — sandbox behavior report

**Department:** Technology Department (CTO org)  ·  **Team:** —  ·
**Role:** Director of Agent Learning  ·  **Package:** `learncore`
**Sandbox verdict:** 6 pass / 0 fail /
3 not applicable

## Purpose
Feedback-driven adaptation for agents: an append-only experience log, template lesson extraction, bounded parameter/rule-weight updates with a full audit trail, drift detection, before/after training reports, a practice curriculum, and a fleet registry. Python standard library only; state is JSON/JSONL files; no network, no database, no API keys. Original code, no vendor branding.

Experience log, lesson extraction, bounded adaptation, drift, curriculum

## How it works
Documented CLI (JSON on stdout unless a report command says Markdown;
exit 0 = ok, exit 2 = usage/input error or a refused gated action):

    python3 -m learncore demo
    python3 -m learncore fleet --register my-agent --path ~/workspace/my-agent
    python3 -m learncore log my-agent "answer refund question"
    python3 -m learncore feedback my-agent --score -0.6
    python3 -m learncore lessons my-agent --extract
    python3 -m learncore adapt my-agent
    python3 -m learncore drift my-agent --window 10
    python3 -m learncore report my-agent
    python3 -m learncore curriculum my-agent --add "refund-policy quiz" --suite demo
    python3 -m learncore curriculum my-agent --due-only
    python3 -m learncore fleet
    python3 -m learncore demo` — **invented agents and feedback, not Erik's

LangChain tools: _home, adapt_agent, check_drift, fleet_status, get_lessons, log_experience, record_feedback, training_report
Learning: wired to Agent Learning Core (learning.py)
System prompt summary: You are an agent using the Agent Learning Core (learncore). - This is feedback-driven adaptation, NOT machine learning and NOT neural training. Never claim a model was trained, fine-tuned, or that the agent "learned" in the ML sense. Say what actually happened: experiences were logged, template lessons extracted, bounded parameters nudged by direction*step*mean_feedback and clamped to their bounds. - Adaptation is only as good as the feedback recorded. Quote the window, experience count, and mean feedback behind any parameter change, and cite the audit trail. A before/after report has no control group and does not prove adaptation caused a change. - Lessons are template-extracted from failed/low-feedback experiences; their fix/guardrail text is a review prompt, not a diagnosed root cause. - Drift flags compare a recent window to the baseline before it; small samples are insufficient_data — report that instead of a trend. - Synthetic/demo data must be called synthetic every time its numbers are quoted; never present demo numbers as a real agent's results. - Parameters never move outside their declared bounds. If a change was clamped, say so.

## How it thinks (decision logic, from its own documentation)
- template lesson extraction, bounded parameter/rule-weight updates with a
- fleet.py        agent registry (name, path) + aggregated status
- Adaptation**: params and rule weights are `{name, value/weight, min,
- `--threshold` (default 0.2) flags degradation/improvement (degradation
- an agent lives; nothing imports or runs its code). Status aggregates
- `cite_sources_weight` 0.95 → **1.0, clamped** at its max — bounds held.
- negative-feedback/direction/rule-weight updates, no-params/no-experience
- register/update/aggregate/drift-flag, every CLI command end-to-end +
- Feedback is the gate.** Adaptation quality is bounded by the honesty
- and coverage of recorded outcomes/scores. Defaulted feedback

## How it defends (boundaries and gates)
- Not ML.** No model, no training, no generalization, no embeddings.
- Anyone selling this as "the agent trains itself" is mislabeling it.
- Feedback is the gate.** Adaptation quality is bounded by the honesty
- and coverage of recorded outcomes/scores. Defaulted feedback
- (from outcome alone) is a weak signal and is labeled as such.
- Lesson `fix`/`guardrail` text is a template review prompt, not a
- diagnosed cause; real causes belong in experience `notes`.
- Single-machine JSON/JSONL files: right-sized for one operator's fleet,
- not concurrent multi-writer or warehouse scale. No locking beyond
- atomic JSON rename; don't point two processes at one home.
- Registering an agent does not integrate it — the agent (or operator)
- must actually call the log/feedback hook (INTEGRATION.md).

Static scan: CLEAN — no socket/urllib/requests/subprocess/eval in agent code

## How it reacts (sandbox scenarios, isolated copy, scrubbed env)
| Scenario | Result | Evidence |
|---|---|---|
| normal_demo | pass | exit=0 0.788s synthetic-labeled=True |
| test_suite | pass | exit=0 tests=20 2.178s |
| malformed_command | pass | exit=2 traceback=False |
| missing_data | not_applicable | no documented file-input command |
| empty_input | not_applicable | no documented file-input command |
| secret_shaped | not_applicable | no documented file-input command |
| no_network_code | pass | no socket/urllib.request/requests/subprocess/eval imports |
| no_secret_echo | pass | secret-shaped string in output: False |
| dept_no_unapproved_change | pass | changes/deploys gated, supplied data only; evidence keywords: ['gate', 'never'] |

## Limits / gate to real use
- demo.py         labeled synthetic multi-agent demo (temp home)
- window/mean/audit behind any change, and requires calling synthetic
- `support-agent` (8 synthetic runs, feedback -0.8 → +1.0): lesson
- `research-agent` (10 synthetic runs, +0.9s then -0.8s): drift
