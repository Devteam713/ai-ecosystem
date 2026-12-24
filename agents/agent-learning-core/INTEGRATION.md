# Integrating learncore into an agent

`learncore` is a single vendorable package, Python standard library only.
No network, no database, no API keys. State is JSON/JSONL files under a
home directory you choose.

## Vendor it

Copy the `learncore/` folder into your agent's repo (or add this repo to
`PYTHONPATH` / install it as a path dependency). That is the whole install:

```bash
cp -r agent-learning-core/learncore  your-agent/learncore
```

Pick a state home per deployment — one home can hold many agents:

```bash
export LEARNCORE_HOME=~/.learncore     # or pass home=... / --home DIR
```

## Add the record-feedback hook

The minimum viable integration is one call after each task, with an honest
outcome and a feedback score in [-1, 1] (human rating, test result mapped
to a score, user thumbs up/down — whatever signal you actually have;
do not invent one):

```python
from learncore import log_experience, record_feedback

def run_task(task: str) -> str:
    result = do_the_work(task)          # your agent's real work
    log_experience(
        home="~/.learncore",            # or None for $LEARNCORE_HOME/.learncore
        agent="my-agent",
        task=task,
        outcome="success" if result.ok else "fail",   # success|fail|partial
        feedback=result.score,          # -1..1; omit to default from outcome
        notes=result.error or "",
        metrics={"latency_s": result.latency_s},
    )
    return result.text

# Later, when a human rates a past run (latest experience if no id):
# record_feedback("~/.learncore", "my-agent", score=-0.6,
#                 experience_id=exp_id, notes="wrong refund window")
```

Feedback corrections never rewrite history: the original experience stays
in `experiences.jsonl`, corrections append to `feedback.jsonl`, and reads
merge the latest correction in.

## Define bounded knobs, then adapt on a schedule

Only parameters with declared bounds and a step size ever move, and only
by `direction * step * mean_feedback` (clamped). Define them once:

```python
from learncore import define_param, adapt, extract_lessons, detect_drift

define_param(home, "my-agent", "search_depth", 3.0, 1.0, 5.0, step=0.5)
define_param(home, "my-agent", "verbosity", 0.5, 0.0, 1.0, step=0.2,
             direction=-1)   # good feedback -> less verbose
define_param(home, "my-agent", "cite_sources_weight", 0.5, 0.0, 1.0,
             step=0.1, kind="rule")

# Periodically (cron, end of run, operator command — your call):
extract_lessons(home, "my-agent")          # template lessons from failures
result = adapt(home, "my-agent", window=20)  # bounded nudges + audit trail
drift = detect_drift(home, "my-agent", window=10)
```

Read current values back where your agent actually uses them:

```python
from learncore import read_params
params = read_params(home, "my-agent")["params"]
search_depth = params["search_depth"]["value"]
```

Every adaptation evaluation — including no-change and clamped ones — is
appended to `agents/my-agent/adaptation_audit.jsonl` with old/new values,
mean feedback, window, and reason. If a knob moved, the audit says why.

## Lessons, curriculum, fleet (optional)

```python
from learncore import (add_task, complete_task, due_tasks,
                       register_agent, fleet_status, training_report)

register_agent(home, "my-agent", path="path/to/my-agent")
add_task(home, "my-agent", "refund-policy quiz", suite="my-agent demo")
complete_task(home, "my-agent", task_id, "success")  # interval doubles
print(fleet_status(home))       # experiences/lessons/drift per agent
print(training_report(home, "my-agent"))  # before/after, with caveats
```

Curriculum tasks are descriptors you record (e.g. from your test/demo
suite); learncore schedules and tracks them, it does not run them.

## LangChain

```python
from learncore.langchain_tools import TOOLS, SYSTEM_PROMPT
# TOOLS: log_experience, record_feedback, get_lessons, adapt_agent,
# check_drift, training_report, fleet_status — @tool-wrapped when
# langchain_core is installed, plain JSON-string functions otherwise.
```

## Honest limits (read before claiming "learning")

- This is **feedback-driven adaptation, not ML/neural training**: no
  model, no gradients, no generalization. Bounded knobs move by a stated
  arithmetic rule; that is all.
- Lesson extraction is template-based. It quotes the recorded task/notes;
  it does not diagnose root causes. Put real causes in `notes`.
- Before/after reports have no control group and do not prove adaptation
  caused any improvement.
- Garbage feedback in, garbage adaptation out — bounds and the audit
  trail limit the blast radius, they do not create signal.
