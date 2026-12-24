# Learning Coach Agent

Generic study tooling: study plans, SM-2 spaced repetition, quiz
generation from supplied notes, progress tracking, and a skill-gap map.
Python 3, standard library only; no network, no content library.
**No curriculum is invented** — topics, cards, notes, levels and logs all
come from the user; missing inputs are **unavailable**, never fabricated.
Original code, no vendor branding.

The gate to real use is explicit: **Erik supplies** his topics/notes/
cards/log. Nothing here knows what he should study or claims to; bundled
example data is labeled synthetic (placeholder topics/skills) everywhere.

## Quick start

```bash
cd ~/workspace/learning-coach-agent
python3 -m learncoach demo                                   # labeled synthetic sample
python3 -m learncoach add-plan --store learn.json --name "My plan" \
    --topics "Topic A,Topic B" --target-date 2027-01-31
python3 -m learncoach list-plans --store learn.json
python3 -m learncoach add-session --store learn.json --plan "My plan" \
    --date 2026-12-24 --topic "Topic A" --minutes 45 --done
python3 -m learncoach add-card --store learn.json --id C1 --front "Q?" --back "A"
python3 -m learncoach due --store learn.json [--as-of 2026-12-24]
python3 -m learncoach review --store learn.json --id C1 --grade 4   # SM-2 grade 0..5
python3 -m learncoach quiz my-notes.txt                      # heuristic extraction, labeled
python3 -m learncoach progress learn.json                    # retention % + streak from log
python3 -m learncoach gaps skills.json                       # current vs target levels
python3 -m unittest discover -s tests -v
```

JSON on stdout. Exit codes: **0** ok, **2** usage/input error with a
clean `error: ...` on stderr.

## What it computes (and limits)

- **Study plans** (`plans.py`): name, user-supplied topics, target date,
  sessions (date/topic/minutes/done). Summary: days until target
  (unavailable without a target date), sessions done, minutes done.
- **Spaced repetition** (`srs.py`): classic SM-2. Ease factor starts
  2.5, floor 1.3, adjusted per grade
  `EF += 0.1 - (5-grade)*(0.08 + (5-grade)*0.02)`. Intervals: 1 day,
  then 6 days, then previous interval x ease. Grade < 3 resets
  repetitions and re-queues at 1 day. Due list = cards due on/before a
  stated date, soonest first. Grades are self-reported honesty.
- **Quiz from notes** (`quiz.py`): labeled heuristics only —
  `Term: definition` (or `Term - definition`) lines become definition
  questions; sentences containing a defined term become cloze questions
  with the term blanked. Every question carries its heuristic source.
  No definitions found -> count 0 with an unavailable note, not invented
  questions. Extraction quality depends on note format.
- **Progress** (`progress.py`): from log rows
  `{"date", "reviewed", "correct"}` — retention % = correct/reviewed,
  streak = consecutive study days ending on the last logged date.
  Empty log -> unavailable, not 0%.
- **Skill gaps**: current vs target level (0..5, self-assessed unless
  the user supplies test results), gap = max(0, target-current),
  priority score = gap x supplied priority (default 3). Missing levels
  -> unavailable row, ranked last.

## LangChain tools

`learncoach/langchain_tools.py`: `due_today`, `quiz_from_notes`,
`progress_from_log`, `skill_gap_map` — JSON strings, wrapped with
`@tool` when `langchain_core` is importable, plain functions otherwise.
`SYSTEM_PROMPT` (also `SYSTEM_PROMPT.md`) forbids invented curriculum
and requires heuristic labeling + synthetic labeling.

## Demo (real run on labeled synthetic data)

`python3 -m learncoach demo` on `examples/` — **generated sample data,
placeholder topics/skills, not Erik's real study record** (see
`examples/README.md`). Rerun 2026-12-24:

- Plan: 3 topics, target 2027-01-31 (**38 days** from 2026-12-24),
  3/4 sessions done, **135 minutes** done
- Due as of 2026-12-24: **2 of 3** cards (C2, C1)
- SM-2 sample: C1 graded 5 -> ease 2.5 -> **2.6**, interval 6 -> **15
  days**, next due **2027-01-08**
- Quiz from synthetic notes: **5 questions** (3 definition + 2 cloze),
  each labeled with its heuristic source
- Progress: 100 reviewed, 81 correct, retention **81.0%**, streak
  **3 days** (2026-12-22..24; the 12-20 session is before the gap)
- Skill gaps: Sample skill A gap 2 x priority 5 = **10.0** (top),
  B = 2.0, C = 0, D unavailable (no levels supplied)

## Testing

12 tests, `python3 -m unittest discover -s tests`, stdlib `unittest`:
plan/session summary + no-target unavailability, SM-2 interval
progression (1 -> 6 -> round(6 x ease)), lapse reset + ease floor 1.3,
due list, quiz heuristics labeled + no-definition refusal, retention/
streak math + empty-log unavailability, skill-gap ranking, full CLI
flow + exit codes, demo on synthetic examples, LangChain tools plain.

## Honest limits / gates

- **Real data gate:** Erik supplies topics, notes, cards and logs.
  This agent contains no syllabus, textbook or question bank.
- SM-2 is a scheduling heuristic, not a memory guarantee; retention %
  measures only what was logged and self-graded.
- Quiz extraction is format-dependent heuristics — review questions
  before trusting them; definitions are quoted from the notes, not
  verified against any source.
- Single JSON store file, in-memory: right-sized for personal study,
  not a learning-management system.

## License

MIT — see LICENSE.
