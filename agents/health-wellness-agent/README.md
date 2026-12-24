# Health & Wellness Agent

Habit / workout / sleep **logging and tracking**: 7- and 30-day
averages, habit streaks, goal progress %. Python 3.12, standard library
only; your data stays in a local JSON file you name. No network, no
wearable/health-app connectors.

**Tracking only — NO medical advice, diagnosis, treatment or
interpretation of whether any value is healthy, anywhere in this tool.**
It reports numbers you logged; health questions belong with a
clinician. Missing metrics are `unavailable`, never zeros or estimates.
Bundled example data is labeled synthetic everywhere.

## Quick start

```bash
cd ~/workspace/health-wellness-agent
python3 -m wellness demo
python3 -m wellness log mylog.json --date 2026-01-15 --sleep 7.5 --workout 30 --steps 8000 --habit meditation=done
python3 -m wellness trends mylog.json [--as-of 2026-01-15]
python3 -m wellness streaks mylog.json --habit meditation
python3 -m wellness goal mylog.json --metric workout_minutes --target 600 --window-days 30
python3 -m wellness goal mylog.json --metric sleep_hours --target 7.5 --mode average
python3 -m unittest discover -s tests -v
```

Entry format: `{"date","sleep_hours"?,"workout_minutes"?,"steps"?,
"habits":{name:true/false}}`. `log` adds/replaces that date in the exact
file you name (local write only; nothing is sent anywhere). JSON on
stdout; exit **0** ok, **2** input error.

## What it computes

- **Trends**: per 7/30-day window — days logged, per-metric average and
  total over days that have a value (missing days excluded, stated),
  habit done/logged day counts.
- **Streaks**: current consecutive done-days ending at `--as-of`
  (default latest entry) and longest run in the log.
- **Goal**: window total (or daily average with `--mode average`) vs
  your target, as progress % with days-with-value count.

## Demo (real run on labeled synthetic data)

`python3 -m wellness demo` — **invented 14-day log**. Rerun 2026-12-24:
7-day sleep average **7.43h** (as logged, no interpretation), 30-day
workout total **415 min** over 14 logged days, meditation streak
current **4** / longest **5**, workout goal 415/600 = **69.2%**.

## LangChain tools

`wellness/langchain_tools.py`: `wellness_trends`, `habit_streak`,
`goal_status` — JSON strings, `@tool` when `langchain_core` is
importable, plain functions otherwise. `SYSTEM_PROMPT` bans medical
advice/diagnosis/interpretation and requires Erik's explicit approval
before health data is sent or shared anywhere.

## Honest limits / gates

- Self-reported log only; no device sync (adding one is a separate,
  explicitly-approved step with its own credentials).
- Averages describe the logged days, which may not be typical days —
  days-logged counts are always shown alongside.
- Learning hook: see LEARNING.md (feedback-driven adaptation, not ML).

## License

MIT — see LICENSE.
