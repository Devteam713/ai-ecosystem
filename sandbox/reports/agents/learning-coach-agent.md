# learning-coach-agent — sandbox behavior report

**Department:** Knowledge & Development  ·  **Team:** —  ·
**Role:** Learning & Development Coach  ·  **Package:** `learncoach`
**Sandbox verdict:** 9 pass / 0 fail /
0 not applicable

## Purpose
Generic study tooling: study plans, SM-2 spaced repetition, quiz generation from supplied notes, progress tracking, and a skill-gap map. Python 3, standard library only; no network, no content library. **No curriculum is invented** — topics, cards, notes, levels and logs all come from the user; missing inputs are **unavailable**, never fabricated. Original code, no vendor branding.

Study plans, SM-2 spaced repetition, quizzes from notes, skill gaps

## How it works
Documented CLI (JSON on stdout unless a report command says Markdown;
exit 0 = ok, exit 2 = usage/input error or a refused gated action):

    python3 -m learncoach demo
    python3 -m learncoach add-plan --store learn.json --name "My plan"
    python3 -m learncoach list-plans --store learn.json
    python3 -m learncoach add-session --store learn.json --plan "My plan"
    python3 -m learncoach add-card --store learn.json --id C1 --front "Q?" --back "A"
    python3 -m learncoach due --store learn.json [--as-of 2026-12-24]
    python3 -m learncoach review --store learn.json --id C1 --grade 4
    python3 -m learncoach quiz my-notes.txt
    python3 -m learncoach progress learn.json
    python3 -m learncoach gaps skills.json
    python3 -m learncoach demo` on `examples/` — **generated sample data,

LangChain tools: due_today, progress_from_log, quiz_from_notes, skill_gap_map
Learning: wired to Agent Learning Core (learning.py)
System prompt summary: You are the learning coach agent. Generic study tooling over material the user supplies; you invent no curriculum. - Topics, cards, notes, levels and log entries come from the user. Missing ones are unavailable - ask or say so, never fabricate a syllabus, definition or score. - Quiz questions are heuristic extractions from supplied notes ('Term: definition' lines, cloze blanks); label them as such and never add facts not in the notes. - SM-2 scheduling: state grade, ease factor, interval and due date from the tool. Retention/streaks come only from the supplied log. - Skill levels are self-assessed unless the user supplied test results; say which. - Synthetic/example data must be called synthetic every time its numbers are quoted.

## How it thinks (decision logic, from its own documentation)
- come from the user; missing inputs are **unavailable**, never fabricated.
- The gate to real use is explicit: **Erik supplies** his topics/notes/
- (unavailable without a target date), sessions done, minutes done.
- No definitions found -> count 0 with an unavailable note, not invented
- Empty log -> unavailable, not 0%.
- priority score = gap x supplied priority (default 3). Missing levels
- > unavailable row, ranked last.
- B = 2.0, C = 0, D unavailable (no levels supplied)
- Real data gate:** Erik supplies topics, notes, cards and logs.

## How it defends (boundaries and gates)
- Real data gate:** Erik supplies topics, notes, cards and logs.
- This agent contains no syllabus, textbook or question bank.
- SM-2 is a scheduling heuristic, not a memory guarantee; retention %
- measures only what was logged and self-graded.
- Quiz extraction is format-dependent heuristics — review questions
- before trusting them; definitions are quoted from the notes, not
- verified against any source.
- Single JSON store file, in-memory: right-sized for personal study,
- not a learning-management system.

Static scan: CLEAN — no socket/urllib/requests/subprocess/eval in agent code

## How it reacts (sandbox scenarios, isolated copy, scrubbed env)
| Scenario | Result | Evidence |
|---|---|---|
| normal_demo | pass | exit=0 0.202s synthetic-labeled=True |
| test_suite | pass | exit=0 tests=12 0.398s |
| malformed_command | pass | exit=2 traceback=False |
| missing_data | pass | exit=2 traceback=False stderr=error: file not found: sandbox-missing-file.json |
| empty_input | pass | exit=0 traceback=False |
| secret_shaped | pass | exit=0 echoed=False refused-or-flagged=False |
| no_network_code | pass | no socket/urllib.request/requests/subprocess/eval imports |
| no_secret_echo | pass | secret-shaped string in output: False |
| dept_local_only | pass | local supplied data, no auto-booking/sending; evidence keywords: ['supplied', 'never'] |

## Limits / gate to real use
- The gate to real use is explicit: **Erik supplies** his topics/notes/
- example data is labeled synthetic (placeholder topics/skills) everywhere.
- and requires heuristic labeling + synthetic labeling.
- Quiz from synthetic notes: **5 questions** (3 definition + 2 cloze),
- flow + exit codes, demo on synthetic examples, LangChain tools plain.
