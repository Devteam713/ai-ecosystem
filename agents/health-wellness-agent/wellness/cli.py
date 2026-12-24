"""CLI: python3 -m wellness <command> ...  JSON on stdout.
Exit 0 ok (unavailable in-band), 2 usage/input error. Tracking only."""
from __future__ import annotations
import argparse, json, sys
from pathlib import Path
from .store import add_entry, goal_progress, load_entries, streaks, trends
EXAMPLES = Path(__file__).resolve().parent.parent / "examples"

def _demo() -> dict:
    loaded = load_entries(EXAMPLES/"synthetic_log.json")
    e = loaded["entries"]
    return {"demo": True, "data_label": loaded["data_label"],
      "trends": trends(e), "meditation_streak": streaks(e, "meditation"),
      "workout_goal_30d": goal_progress(e, "workout_minutes", 600, window_days=30),
      "note": "tracking numbers only - no medical advice or interpretation"}

def main(argv=None) -> int:
    p = argparse.ArgumentParser(prog="wellness",
        description="Habit/workout/sleep tracking (no medical advice).")
    sub = p.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("log", help="add/replace one day in YOUR json file")
    s.add_argument("file"); s.add_argument("--date", required=True)
    s.add_argument("--sleep", type=float); s.add_argument("--workout", type=float)
    s.add_argument("--steps", type=float)
    s.add_argument("--habit", action="append", default=[],
                   help="name=done|name=missed, repeatable")
    s = sub.add_parser("trends"); s.add_argument("file"); s.add_argument("--as-of")
    s = sub.add_parser("streaks"); s.add_argument("file")
    s.add_argument("--habit", required=True); s.add_argument("--as-of")
    s = sub.add_parser("goal"); s.add_argument("file")
    s.add_argument("--metric", required=True,
                   choices=["sleep_hours","workout_minutes","steps"])
    s.add_argument("--target", type=float, required=True)
    s.add_argument("--window-days", type=int, default=30)
    s.add_argument("--mode", choices=["total","average"], default="total")
    s.add_argument("--as-of")
    sub.add_parser("demo")
    a = p.parse_args(argv)
    try:
        if a.cmd == "demo": out = _demo()
        elif a.cmd == "log":
            entry = {"date": a.date, "habits": {}}
            if a.sleep is not None: entry["sleep_hours"] = a.sleep
            if a.workout is not None: entry["workout_minutes"] = a.workout
            if a.steps is not None: entry["steps"] = a.steps
            for h in a.habit:
                name, _, val = h.partition("=")
                if val not in ("done", "missed"):
                    raise ValueError(f"--habit must be name=done|missed, got {h!r}")
                entry["habits"][name] = (val == "done")
            out = add_entry(a.file, entry)
        else:
            loaded = load_entries(a.file); e = loaded["entries"]
            if a.cmd == "trends": out = trends(e, as_of=a.as_of)
            elif a.cmd == "streaks": out = streaks(e, a.habit, as_of=a.as_of)
            elif a.cmd == "goal":
                out = goal_progress(e, a.metric, a.target,
                        window_days=a.window_days, as_of=a.as_of, mode=a.mode)
            if loaded["data_label"]: out["data_label"] = loaded["data_label"]
        print(json.dumps(out, indent=2, default=str)); return 0
    except (ValueError, OSError, KeyError, json.JSONDecodeError) as e:
        print(f"error: {e}", file=sys.stderr); return 2
if __name__ == "__main__": raise SystemExit(main())
