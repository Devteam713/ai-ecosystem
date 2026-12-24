"""Daily supervisor report: registry + health + queue + escalations."""
from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path

from .escalation import evaluate_escalations
from .health import health_report
from .registry import scan_workspace
from .state import State


def daily_report(workspace: str | Path, state: State | None = None,
                 zip_dir=None, stale_days: int = 30,
                 run_tests: bool = False, data_label: str | None = None,
                 timeout: int = 120) -> dict:
    runs = state.runs if state else None
    registry = scan_workspace(workspace, zip_dir=zip_dir, runs=runs)
    health = health_report(workspace, zip_dir=zip_dir,
                           stale_days=stale_days, run_tests=run_tests,
                           runs=runs, timeout=timeout)
    tasks = state.tasks if state else []
    return {
        "report": "daily_supervisor_report",
        "date": datetime.now(timezone.utc).date().isoformat(),
        "data_label": data_label or
            "REAL local workspace scan (read-only); counts are from "
            "files actually present",
        "workspace": registry["workspace"],
        "registry_summary": {k: registry[k] for k in
                             ("agents_found", "with_tests", "with_readme",
                              "with_system_prompt", "with_zip",
                              "with_env_file", "discovery_rule")},
        "health_summary": {"counts": health["counts"],
                           "stale_days": stale_days,
                           "tests_executed": health["tests_executed"]},
        "queue_summary": (state.queue_summary() if state else
                          {"available": False,
                           "reason": "no state file provided"}),
        "missing_tests": [a["name"] for a in registry["agents"]
                          if not a["has_tests"]],
        "missing_readme": [a["name"] for a in registry["agents"]
                           if not a["has_readme"]],
        "missing_zip": [a["name"] for a in registry["agents"]
                        if not a["zip"]["available"]],
        "escalations": evaluate_escalations(health, tasks),
        "agents": registry["agents"],
        "health": health["results"],
        "open_tasks": [t for t in tasks
                       if t["status"] not in ("done", "failed")],
        "limits": "Read-only scan. No auto-fix/deploy/push. Test suites "
                  "run only with --run-tests. Last-run is unavailable "
                  "unless the supervisor recorded it in the state file.",
    }


def render_markdown(rep: dict) -> str:
    r, h, q = (rep["registry_summary"], rep["health_summary"],
               rep["queue_summary"])
    lines = [f"# Daily Supervisor Report — {rep['date']}", "",
             f"_{rep['data_label']}_", "",
             f"- Workspace: `{rep['workspace']}`",
             f"- Agents found: **{r['agents_found']}** "
             f"(tests {r['with_tests']}, README {r['with_readme']}, "
             f"SYSTEM_PROMPT {r['with_system_prompt']}, "
             f"zip {r['with_zip']}, .env present {r['with_env_file']})",
             f"- Health: healthy {h['counts']['healthy']}, "
             f"warning {h['counts']['warning']}, "
             f"critical {h['counts']['critical']} "
             f"(stale > {h['stale_days']}d; tests executed: "
             f"{h['tests_executed']})"]
    if q.get("available") is False:
        lines.append(f"- Queue: unavailable ({q['reason']})")
    else:
        lines.append(f"- Queue: {q['total']} tasks, {q['by_status']}, "
                     f"unassigned open {q['unassigned_open']}")
    lines += ["", "## Escalations (Erik approval required; no auto-fix)"]
    if rep["escalations"]:
        lines += [f"- **{e['level']}** `{e['subject']}`: {e['reason']} "
                  f"→ {e['recommended_action']}"
                  for e in rep["escalations"]]
    else:
        lines.append("- None.")
    for title, key in (("Missing tests", "missing_tests"),
                       ("Missing README", "missing_readme"),
                       ("Missing zip", "missing_zip")):
        lines += ["", f"## {title} ({len(rep[key])})",
                  ", ".join(f"`{n}`" for n in rep[key]) or "None."]
    lines += ["", "## Agents", "",
              "| Agent | Tests | README | Zip | Last modified | Health |",
              "|---|---|---|---|---|---|"]
    health_by = {x["name"]: x["status"] for x in rep["health"]}
    for a in rep["agents"]:
        lm = a["last_modified"]
        lines.append(
            f"| {a['name']} | {a['test_file_count']} | "
            f"{'yes' if a['has_readme'] else 'NO'} | "
            f"{'yes' if a['zip']['available'] else 'NO'} | "
            f"{lm[:10] if isinstance(lm, str) else 'unavailable'} | "
            f"{health_by.get(a['name'], 'unavailable')} |")
    lines += ["", f"_{rep['limits']}_", ""]
    return "\n".join(lines)
