"""JSON entry store + trends/streaks/goals. Entry:
{date, sleep_hours?, workout_minutes?, steps?, habits?: {name: true/false}}
Missing metric = not logged (unavailable), never treated as zero.
Numbers are reported as logged - no health interpretation anywhere."""
from __future__ import annotations
import json
from datetime import date, timedelta
from pathlib import Path

METRICS = ("sleep_hours", "workout_minutes", "steps")

def load_entries(path) -> dict:
    p = Path(path)
    if not p.exists(): raise ValueError(f"file not found: {path}")
    data = json.loads(p.read_text(encoding="utf-8"))
    entries = data["entries"] if isinstance(data, dict) else data
    label = data.get("_label") if isinstance(data, dict) else None
    norm = []
    for e in entries:
        if not e.get("date"): raise ValueError("every entry needs a date")
        date.fromisoformat(e["date"])  # validate
        row = {"date": e["date"], "habits": e.get("habits") or {}}
        for m in METRICS:
            row[m] = float(e[m]) if e.get(m) is not None else None
        norm.append(row)
    norm.sort(key=lambda r: r["date"])
    return {"entries": norm, "data_label": label,
            "synthetic_sample": bool(label and "SYNTHETIC" in label.upper())}

def add_entry(path, entry) -> dict:
    """Append/replace-by-date in the user's own JSON file (local write to
    the exact path the user named; nothing is sent anywhere)."""
    p = Path(path)
    data = {"entries": []}
    if p.exists():
        data = json.loads(p.read_text(encoding="utf-8"))
        if isinstance(data, list): data = {"entries": data}
    if not entry.get("date"): raise ValueError("entry needs a date")
    date.fromisoformat(entry["date"])
    entries = [e for e in data.get("entries", []) if e.get("date") != entry["date"]]
    entries.append(entry); entries.sort(key=lambda e: e["date"])
    data["entries"] = entries
    p.write_text(json.dumps(data, indent=2), encoding="utf-8")
    return {"written": str(p), "date": entry["date"], "total_entries": len(entries)}

def _ref(entries, as_of):
    if as_of: return date.fromisoformat(as_of)
    if not entries: raise ValueError("no entries")
    return date.fromisoformat(entries[-1]["date"])

def trends(entries, as_of=None, windows=(7, 30)) -> dict:
    ref = _ref(entries, as_of)
    out = {"as_of": ref.isoformat(), "entry_count": len(entries), "windows": {}}
    for w in windows:
        start = ref - timedelta(days=w - 1)
        rows = [e for e in entries if start <= date.fromisoformat(e["date"]) <= ref]
        win = {"days_in_window": w, "days_logged": len(rows), "metrics": {}}
        for m in METRICS:
            vals = [e[m] for e in rows if e[m] is not None]
            win["metrics"][m] = (
                {"average": round(sum(vals)/len(vals), 2), "total": round(sum(vals), 2),
                 "days_with_value": len(vals), "available": True}
                if vals else {"value": None, "available": False,
                              "reason": f"no {m} logged in this window"})
        habit_names = sorted({h for e in rows for h in e["habits"]})
        win["habits"] = {h: {"done_days": sum(1 for e in rows if e["habits"].get(h)),
                             "logged_days": sum(1 for e in rows if h in e["habits"])}
                         for h in habit_names}
        out["windows"][f"{w}d"] = win
    out["note"] = "averages over days with a logged value; missing days are not zeros"
    return out

def streaks(entries, habit, as_of=None) -> dict:
    """Current streak = consecutive done-days ending at as_of (or latest
    entry); longest = best run anywhere in the log."""
    ref = _ref(entries, as_of)
    done = {date.fromisoformat(e["date"]) for e in entries if e["habits"].get(habit)}
    if not done:
        return {"habit": habit, "current_streak_days": 0, "longest_streak_days": 0,
                "total_done_days": 0, "available": False,
                "reason": f"habit {habit!r} never logged as done"}
    cur, d = 0, ref
    while d in done: cur += 1; d -= timedelta(days=1)
    longest = run = 0; prev = None
    for d in sorted(done):
        run = run + 1 if prev and (d - prev).days == 1 else 1
        longest = max(longest, run); prev = d
    return {"habit": habit, "as_of": ref.isoformat(),
            "current_streak_days": cur, "longest_streak_days": longest,
            "total_done_days": len(done), "available": True}

def goal_progress(entries, metric, target, window_days=30, as_of=None,
                  mode="total") -> dict:
    """mode total: sum in window vs target. mode average: daily average
    (over logged days) vs target. Progress % only - no judgement."""
    if metric not in METRICS: raise ValueError(f"metric must be one of {METRICS}")
    if target <= 0: raise ValueError("target must be > 0")
    if mode not in ("total", "average"): raise ValueError("mode: total|average")
    ref = _ref(entries, as_of)
    start = ref - timedelta(days=window_days - 1)
    vals = [e[metric] for e in entries
            if start <= date.fromisoformat(e["date"]) <= ref and e[metric] is not None]
    if not vals:
        return {"metric": metric, "available": False, "value": None,
                "reason": f"no {metric} logged in the last {window_days} days"}
    current = sum(vals) if mode == "total" else sum(vals)/len(vals)
    return {"metric": metric, "mode": mode, "window_days": window_days,
            "as_of": ref.isoformat(), "current": round(current, 2),
            "target": target, "progress_pct": round(current/target*100, 1),
            "days_with_value": len(vals), "available": True}
