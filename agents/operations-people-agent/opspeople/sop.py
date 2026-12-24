"""SOP / task checklist runs: instantiate a run from a template and
track completion of existing runs.

Template JSON: {"sop": "Opening checklist", "tasks": [
  {"id": "t1", "title": "...", "assignee": "role-or-name",
   "offset_days": 0}, ...]}
Runs JSON: {"runs": [{"run_id": "...", "sop": "...", "started": "YYYY-MM-DD",
  "tasks": [{"id","title","assignee","due","done": bool,
             "completed_at","status"}]}]}
A bare list of runs, or a single run object, is also accepted.
Overdue is computed only against an explicit as_of date - without one it
is unavailable rather than silently using today.
"""
from __future__ import annotations

from datetime import timedelta

from .ingest import IngestError, is_synthetic_json, parse_bool, parse_date, r2


def create_run(template: dict, start, run_id: str | None = None) -> dict:
    if not isinstance(template, dict) or not isinstance(
            template.get("tasks"), list) or not template["tasks"]:
        raise IngestError("template JSON needs a non-empty 'tasks' list")
    start_date = parse_date(start)
    if start_date is None:
        raise IngestError(f"invalid start date: {start!r} (use YYYY-MM-DD)")
    tasks = []
    for i, t in enumerate(template["tasks"], 1):
        if not isinstance(t, dict) or not t.get("title"):
            raise IngestError(f"template task {i} needs a 'title'")
        offset = t.get("offset_days", 0)
        try:
            offset = int(offset)
        except (TypeError, ValueError):
            raise IngestError(f"template task {i}: offset_days must be an "
                              "integer") from None
        tasks.append({
            "id": t.get("id") or f"t{i}", "title": t["title"],
            "assignee": t.get("assignee"),
            "due": (start_date + timedelta(days=offset)).isoformat(),
            "done": False, "completed_at": None, "status": "open",
        })
    return {
        "run_id": run_id or f"{template.get('sop', 'sop')}-{start_date}",
        "sop": template.get("sop"), "started": start_date.isoformat(),
        "synthetic_sample": is_synthetic_json(template),
        "tasks": tasks,
        "note": "New run generated from template; all tasks open. Save this "
                "JSON and update done/completed_at as work completes.",
    }


def _runs_from(data) -> list:
    if isinstance(data, dict) and isinstance(data.get("runs"), list):
        return data["runs"]
    if isinstance(data, list):
        return data
    if isinstance(data, dict) and isinstance(data.get("tasks"), list):
        return [data]
    raise IngestError("runs JSON must be {runs: [...]}, a list of runs, or "
                      "one run object with a tasks list")


def _task_done(task: dict):
    done = parse_bool(task.get("done"))
    if done is None:
        done = parse_bool(task.get("status"))
    if done is None and task.get("completed_at"):
        done = True
    return done  # None = state not stated, counted separately


def sop_status(data, as_of=None) -> dict:
    as_of_date = parse_date(as_of) if as_of else None
    if as_of and as_of_date is None:
        raise IngestError(f"invalid as_of date: {as_of!r} (use YYYY-MM-DD)")
    runs_out = []
    totals = {"runs": 0, "tasks": 0, "done": 0, "open": 0, "blocked": 0,
              "state_unknown": 0, "overdue": 0}
    for run in _runs_from(data):
        if not isinstance(run, dict) or not isinstance(run.get("tasks"), list):
            raise IngestError("each run needs a 'tasks' list")
        tasks, done, blocked, unknown, overdue = [], 0, 0, 0, []
        for t in run["tasks"]:
            state = _task_done(t)
            is_blocked = str(t.get("status", "")).strip().lower() == "blocked"
            due = parse_date(t.get("due"))
            is_overdue = None
            if as_of_date is not None:
                is_overdue = bool(state is False and due and due < as_of_date)
                if is_overdue:
                    overdue.append(t.get("id") or t.get("title"))
            done += state is True
            blocked += is_blocked
            unknown += state is None
            tasks.append({
                "id": t.get("id"), "title": t.get("title"),
                "assignee": t.get("assignee"),
                "due": due.isoformat() if due else t.get("due"),
                "done": state, "blocked": is_blocked,
                "completed_at": t.get("completed_at"),
                "overdue": is_overdue,
            })
        total = len(tasks)
        runs_out.append({
            "run_id": run.get("run_id"), "sop": run.get("sop"),
            "started": run.get("started"),
            "tasks_total": total, "tasks_done": done,
            "tasks_open": total - done - unknown,
            "tasks_blocked": blocked, "tasks_state_unknown": unknown,
            "completion_pct": r2(done / total * 100) if total else None,
            "complete": total > 0 and done == total,
            "overdue_tasks": (overdue if as_of_date else None),
            "tasks": tasks,
        })
        totals["runs"] += 1
        totals["tasks"] += total
        totals["done"] += done
        totals["open"] += total - done - unknown
        totals["blocked"] += blocked
        totals["state_unknown"] += unknown
        totals["overdue"] += len(overdue)
    result = {
        "synthetic_sample": is_synthetic_json(data),
        "as_of": as_of_date.isoformat() if as_of_date else None,
        "runs": runs_out,
        "totals": {**totals,
                   "completion_pct": (r2(totals["done"] / totals["tasks"]
                                         * 100) if totals["tasks"] else None),
                   "overdue": (totals["overdue"] if as_of_date else None)},
        "notes": ["A task counts done only from done/status/completed_at in "
                  "the file; unstated state is counted as unknown, not open "
                  "or done."],
    }
    if not as_of_date:
        result["overdue_unavailable_reason"] = (
            "pass --as-of YYYY-MM-DD; overdue is not computed against an "
            "assumed today")
    return result
