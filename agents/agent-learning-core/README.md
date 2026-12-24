# Agent Learning Core

Feedback-driven adaptation for agents: an append-only experience log,
template lesson extraction, bounded parameter/rule-weight updates with a
full audit trail, drift detection, before/after training reports, a
practice curriculum, and a fleet registry. Python standard library only;
state is JSON/JSONL files; no network, no database, no API keys. Original
code, no vendor branding.

**Honest label, up front: this is NOT machine learning and NOT neural
training.** No model is trained, no gradients exist, nothing generalizes.
What "learning" means here, exactly: recorded feedback nudges declared,
bounded knobs by `value += direction * step * mean_feedback` (clamped to
`[min, max]`), failures become template lessons, and every change is
audited so an operator can see why a knob moved. If the feedback signal
is garbage, the adaptation is garbage — bounds limit the blast radius,
they do not create signal.

## Quick start

```bash
cd ~/workspace/agent-learning-core
python3 -m learncore demo                    # labeled synthetic multi-agent run
export LEARNCORE_HOME=~/.learncore           # or pass --home DIR before the command
python3 -m learncore fleet --register my-agent --path ~/workspace/my-agent
python3 -m learncore log my-agent "answer refund question" \
    --outcome fail --feedback -0.8 --notes "wrong refund window" \
    --metric latency_s=2.5
python3 -m learncore feedback my-agent --score -0.6        # rate latest (or --experience-id)
python3 -m learncore lessons my-agent --extract            # template lessons from failures
python3 -m learncore adapt my-agent \
    --define depth=0.5:0:1:0.2 \
    --define verbosity=0.5:0:1:0.2:-1 \
    --define-rule cite_sources=0.5:0:1:0.1
python3 -m learncore drift my-agent --window 10
python3 -m learncore report my-agent                       # Markdown (--format json)
python3 -m learncore curriculum my-agent --add "refund-policy quiz" --suite demo
python3 -m learncore curriculum my-agent --due-only
python3 -m learncore fleet                                 # fleet status
python3 -m unittest discover -s tests -v                   # 20 tests
```

JSON on stdout except `report` (Markdown by default). Exit codes: **0**
ok, **2** usage/input error with a clean `error: ...` on stderr. Home
defaults to `$LEARNCORE_HOME` or `./.learncore`.

## Architecture

```
learncore/
  store.py        home layout, atomic JSON writes, JSONL append/read
  experience.py   append-only experience log + feedback overrides (latest wins)
  lessons.py      template extraction + token-overlap dedupe/merge
  adaptation.py   bounded gradient-free updates + append-only audit trail
  drift.py        recent window vs baseline window (feedback + success rate)
  reports.py      before/after metrics (midpoint or --split-at), Markdown
  curriculum.py   practice tasks, spaced-repetition-lite intervals
  fleet.py        agent registry (name, path) + aggregated status
  demo.py         labeled synthetic multi-agent demo (temp home)
  cli.py          argparse subcommands, exit-code contract
  langchain_tools.py  7 tools (plain functions if langchain_core absent)
                      + SYSTEM_PROMPT
```

State layout: `<home>/fleet.json` and per agent
`<home>/agents/<agent>/{experiences,feedback,adaptation_audit}.jsonl`,
`{lessons,params,curriculum}.json`. The package is vendorable as a single
folder — see INTEGRATION.md for the record-feedback hook any agent adds.

## How each piece works (and its limits)

- **Experience log**: `{id, agent, task, outcome success|fail|partial,
  feedback -1..1, notes, timestamp, metrics}` appended to JSONL, never
  rewritten. Feedback omitted at log time defaults from outcome
  (1/0/-1) and is labeled `feedback_defaulted`. Later ratings append to
  `feedback.jsonl` and merge on read, latest wins — originals stay.
- **Lessons**: shape `{id, title, broke, fix, guardrail, agent,
  source_experience_ids}`, compatible-ish with the project-memory
  datapack lesson shape. Extraction is **template-based** from `fail` or
  feedback ≤ -0.3 experiences: it quotes the recorded task/notes and
  writes review prompts, because a template cannot know the root cause.
  Dedupe is token-overlap (Jaccard ≥ 0.6) against existing lessons;
  near-duplicates merge their source experience id instead of duplicating.
- **Adaptation**: params and rule weights are `{name, value/weight, min,
  max, step, direction}`. One pass computes mean feedback over the last
  `--window` experiences (default 20) and applies
  `value += direction * step * mean_feedback`, clamped to bounds.
  `direction=-1` is for knobs that should move down on good feedback
  (verbosity, retries) — the operator chooses it; code cannot infer it.
  Every evaluation, including no-change and clamped ones, lands in
  `adaptation_audit.jsonl` with old/new/delta/mean/window/reason.
- **Drift**: recent window vs the baseline window immediately before it,
  on mean feedback and strict success rate. Either delta beyond
  `--threshold` (default 0.2) flags degradation/improvement (degradation
  wins ties — both deltas are always reported). Too little history →
  `insufficient_data`, never a dressed-up trend.
- **Training reports**: before/after success rate + mean feedback
  (midpoint split, or `--split-at`), lessons added, params changed
  (from the audit trail), current params, drift. Caveat baked into every
  report: no control group, so before/after does not prove adaptation
  caused a change.
- **Curriculum**: practice-task descriptors (e.g. from an agent's own
  test/demo suite) with due dates. Completion adjusts the interval —
  success ×2 (cap 30d), partial ×1.5, fail reset to 1d — and records
  history. learncore schedules/tracks; it does not run the tasks.
- **Fleet**: register agents by name + path (registration records where
  an agent lives; nothing imports or runs its code). Status aggregates
  experiences, lessons, params/rules, feedback trend (drift over half
  the history, cap 10), last training (latest audit entry), and due
  curriculum tasks per agent, including unregistered agents with data.

## LangChain tools

`learncore/langchain_tools.py`: `log_experience`, `record_feedback`,
`get_lessons`, `adapt_agent`, `check_drift`, `training_report`,
`fleet_status` — JSON strings, wrapped with `@tool` when `langchain_core`
is importable, plain functions otherwise. `SYSTEM_PROMPT` (also
`SYSTEM_PROMPT.md`) forbids claiming ML training, requires quoting the
window/mean/audit behind any change, and requires calling synthetic
data synthetic.

## Demo (real run on labeled synthetic data)

`python3 -m learncore demo` — **invented agents and feedback, not Erik's
or any real agent's records** — rerun 2026-12-24:

- `support-agent` (8 synthetic runs, feedback -0.8 → +1.0): lesson
  extraction created **1** lesson and merged **1** near-duplicate failure
  into it (2 source experiences). Adaptation over the last 4 (mean
  feedback +0.85): `verbosity` 0.5 → **0.33** (direction -1),
  `cite_sources_weight` 0.95 → **1.0, clamped** at its max — bounds held.
  Before/after: success rate 0.0 → 1.0, mean feedback -0.4 → +0.85.
- `research-agent` (10 synthetic runs, +0.9s then -0.8s): drift
  **degradation flagged**, Δfeedback **-1.58**, Δsuccess rate **-1.0**
  (window 5 vs 5); adaptation moved `search_depth` 3.0 → **2.62**;
  5 failures deduped into 1 lesson.
- Fleet: 2 agents, 18 experiences, 2 lessons,
  `flagged_drift: ["research-agent"]`. Curriculum quiz completed with
  success → interval 1d → 2d.

These numbers show the arithmetic runs; they are not evidence any real
agent improved.

## Testing

20 tests, `python3 -m unittest discover -s tests`, stdlib `unittest`:
log/read roundtrip + metrics, feedback defaulting/labeling, validation
(incl. path-traversal agent names), feedback override latest-wins with
the original log untouched, lesson extraction shape + re-extract skip,
dedupe merge of source ids, adaptation formula + clamp + audit,
negative-feedback/direction/rule-weight updates, no-params/no-experience
statuses, drift degradation/improvement/stable/insufficient, before/after
report math, curriculum intervals + due + idempotent add, fleet
register/update/aggregate/drift-flag, every CLI command end-to-end +
exit code 2 on bad input, demo assertions, LangChain tools as plain
functions.

## Honest limits / gates

- **Not ML.** No model, no training, no generalization, no embeddings.
  Anyone selling this as "the agent trains itself" is mislabeling it.
- **Feedback is the gate.** Adaptation quality is bounded by the honesty
  and coverage of recorded outcomes/scores. Defaulted feedback
  (from outcome alone) is a weak signal and is labeled as such.
- Lesson `fix`/`guardrail` text is a template review prompt, not a
  diagnosed cause; real causes belong in experience `notes`.
- Single-machine JSON/JSONL files: right-sized for one operator's fleet,
  not concurrent multi-writer or warehouse scale. No locking beyond
  atomic JSON rename; don't point two processes at one home.
- Registering an agent does not integrate it — the agent (or operator)
  must actually call the log/feedback hook (INTEGRATION.md).

## License

MIT — see LICENSE.
