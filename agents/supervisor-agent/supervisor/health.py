"""Health checks per agent. Test suites run ONLY on explicit request
(run_tests=True / CLI --run-tests): running tests executes that agent's
code, so it is never the default and never triggered by a plain scan.
"""
from __future__ import annotations

import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

from .registry import describe_agent, discover_agent_dirs


def run_test_suite(agent_dir: str | Path, timeout: int = 120) -> dict:
    d = Path(agent_dir).expanduser()
    if not (d / "tests").is_dir():
        return {"available": False,
                "reason": "no tests/ directory to run"}
    try:
        proc = subprocess.run(
            [sys.executable, "-m", "unittest", "discover", "-s", "tests"],
            cwd=str(d), capture_output=True, text=True, timeout=timeout)
        tail = (proc.stderr or proc.stdout or "").strip().splitlines()[-5:]
        return {"available": True, "passed": proc.returncode == 0,
                "returncode": proc.returncode, "output_tail": tail}
    except subprocess.TimeoutExpired:
        return {"available": True, "passed": False, "timed_out": True,
                "timeout_seconds": timeout}
    except OSError as e:
        return {"available": False, "reason": f"could not run tests: {e}"}


def health_check(agent: dict, stale_days: int = 30,
                 run_tests: bool = False, timeout: int = 120,
                 now: datetime | None = None) -> dict:
    """agent: a registry entry from describe_agent/scan_workspace."""
    now = now or datetime.now(timezone.utc)
    issues: list[dict] = []

    def issue(level, code, detail):
        issues.append({"level": level, "code": code, "detail": detail})

    if not agent.get("exists"):
        issue("critical", "missing_dir", agent.get("reason", "missing"))
        return {"name": agent["name"], "status": "critical",
                "issues": issues, "tests_run": None}
    if not agent["has_readme"]:
        issue("warning", "no_readme", "README.md missing")
    if not agent["has_system_prompt"]:
        issue("warning", "no_system_prompt", "SYSTEM_PROMPT.md missing")
    if not agent["has_tests"]:
        issue("warning", "no_tests", "no test files found")
    if not agent["zip"]["available"]:
        issue("warning", "no_zip", agent["zip"]["reason"])
    if agent.get("has_env_file"):
        issue("warning", "env_file_present",
              ".env present (contents not read) - verify it is not "
              "committed/shared")
    age_days = None
    lm = agent["last_modified"]
    if isinstance(lm, str):
        age_days = round((now - datetime.fromisoformat(lm)).total_seconds()
                         / 86400, 1)
        if age_days > stale_days:
            issue("warning", "stale_output",
                  f"newest file is {age_days} days old "
                  f"(threshold {stale_days})")
    else:
        issue("warning", "no_files", lm.get("reason", "no files"))
    tests_run = None
    if run_tests:
        tests_run = run_test_suite(agent["path"], timeout=timeout)
        if tests_run.get("available") and not tests_run.get("passed"):
            issue("critical", "tests_failed",
                  "test suite failed or timed out (see tests_run)")
    status = ("critical" if any(i["level"] == "critical" for i in issues)
              else "warning" if issues else "healthy")
    return {"name": agent["name"], "status": status, "issues": issues,
            "age_days": age_days, "tests_run": tests_run}


def health_report(workspace: str | Path, zip_dir=None, stale_days: int = 30,
                  run_tests: bool = False, only: str | None = None,
                  timeout: int = 120, runs: dict | None = None) -> dict:
    ws = Path(workspace).expanduser()
    zd = Path(zip_dir).expanduser() if zip_dir else ws / "your_files"
    dirs = discover_agent_dirs(ws)
    if only:
        dirs = [d for d in dirs if d.name == only]
        if not dirs:
            raise ValueError(f"agent not found in workspace: {only}")
    results = [health_check(describe_agent(d, zip_dir=zd, runs=runs),
                            stale_days=stale_days, run_tests=run_tests,
                            timeout=timeout) for d in dirs]
    counts = {s: sum(1 for r in results if r["status"] == s)
              for s in ("healthy", "warning", "critical")}
    return {"workspace": str(ws), "stale_days": stale_days,
            "tests_executed": bool(run_tests),
            "agents_checked": len(results), "counts": counts,
            "results": results}
