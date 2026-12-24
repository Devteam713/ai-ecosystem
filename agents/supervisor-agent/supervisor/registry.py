"""Registry: discover agent directories under a workspace, read-only.

Discovery rule (explicit, no guessing): a directory is an agent if its
name ends in "-agent", or it is in EXTRA_AGENTS (known Erik agent dirs
that do not follow the suffix convention) and exists. Everything else
is ignored. Only file *existence* and mtimes are read - never contents,
never .env values (presence of an env file is flagged as a boolean so
Erik can verify it is not committed; its contents are never opened).
"""
from __future__ import annotations

import os
from datetime import datetime, timezone
from pathlib import Path

EXTRA_AGENTS = ("rekit", "six-agent-meme-desk", "weather-agent-tui")
SKIP_DIRS = {".git", "__pycache__", "node_modules", ".venv", "venv",
             "dist", "build", ".next", "target"}
MAX_FILES_SCANNED = 5000


def _iso(ts: float) -> str:
    return datetime.fromtimestamp(ts, tz=timezone.utc).isoformat()


def discover_agent_dirs(workspace: str | Path) -> list[Path]:
    ws = Path(workspace).expanduser()
    if not ws.is_dir():
        raise ValueError(f"workspace not a directory: {ws}")
    found = []
    for child in sorted(ws.iterdir(), key=lambda p: p.name):
        if not child.is_dir() or child.name.startswith("."):
            continue
        if child.name.endswith("-agent") or child.name in EXTRA_AGENTS:
            found.append(child)
    return found


def _walk(agent_dir: Path) -> tuple[list[Path], bool]:
    """List files, pruning heavy dirs; cap total scanned."""
    files: list[Path] = []
    for dirpath, dirnames, filenames in os.walk(agent_dir):
        dirnames[:] = [d for d in dirnames if d not in SKIP_DIRS]
        for fn in filenames:
            if len(files) >= MAX_FILES_SCANNED:
                return files, True
            files.append(Path(dirpath) / fn)
    return files, False


def describe_agent(agent_dir: str | Path, zip_dir: str | Path | None = None,
                   runs: dict | None = None) -> dict:
    """Registry entry for one agent dir. Missing items are unavailable."""
    d = Path(agent_dir).expanduser()
    if not d.is_dir():
        return {"name": d.name, "path": str(d), "exists": False,
                "available": False,
                "reason": "directory does not exist"}
    files, truncated = _walk(d)
    rel = [f.relative_to(d) for f in files]
    test_files = [str(r) for r in rel
                  if r.parts and r.parts[0] != "examples" and (
                      (r.parts[0] == "tests" and r.suffix == ".py")
                  or (r.name.startswith("test_") and r.suffix == ".py")
                      or (r.name.endswith("_test.py")))]
    newest = max((f.stat().st_mtime for f in files), default=None)
    zip_path = None
    if zip_dir is not None:
        cand = Path(zip_dir).expanduser() / f"{d.name}.zip"
        if cand.is_file():
            zip_path = str(cand)
    run = (runs or {}).get(d.name)
    # learning metrics from local fallback log (count only, never contents beyond outcome/feedback)
    learning_metrics={"available": False, "reason": "no .learning/experiences.jsonl yet"}
    lf=d/".learning"/"experiences.jsonl"
    if (d/"LEARNING.md").is_file():
        learning_metrics={"available": True, "wired": True, "experiences": 0, "lessons": 0, "feedback_trend": "insufficient_data", "last_training": None}
        if lf.is_file():
            import json as _j
            recs=[]
            for line in lf.read_text(errors="ignore").splitlines():
                try: recs.append(_j.loads(line))
                except Exception: pass
            learning_metrics["experiences"]=len(recs)
            learning_metrics["last_training"]=recs[-1].get("timestamp") if recs else None
    return {
        "name": d.name,
        "path": str(d),
        "exists": True,
        "has_readme": (d / "README.md").is_file(),
        "has_system_prompt": (d / "SYSTEM_PROMPT.md").is_file(),
        "has_tests": bool(test_files),
        "test_files": sorted(test_files),
        "test_file_count": len(test_files),
        "python_file_count": sum(1 for r in rel if r.suffix == ".py"),
        "file_count_scanned": len(files),
        "scan_truncated": truncated,
        "has_env_file": (d / ".env").is_file(),  # presence only, never read
        "zip": ({"available": True, "path": zip_path} if zip_path else
                {"available": False,
                 "reason": "no <name>.zip in zip dir"
                           if zip_dir else "zip dir not provided"}),
        "last_modified": (_iso(newest) if newest else
                          {"available": False, "reason": "no files found"}),
        "learning": learning_metrics,
        "last_run": (run if run else
                     {"available": False,
                      "reason": "no supervisor-recorded run in state file"}),
    }


def scan_workspace(workspace: str | Path,
                   zip_dir: str | Path | None = None,
                   runs: dict | None = None) -> dict:
    """Full registry scan. Default zip dir: <workspace>/your_files."""
    ws = Path(workspace).expanduser()
    zd = Path(zip_dir).expanduser() if zip_dir else ws / "your_files"
    agents = [describe_agent(d, zip_dir=zd, runs=runs)
              for d in discover_agent_dirs(ws)]
    return {
        "workspace": str(ws),
        "zip_dir": str(zd),
        "discovery_rule": "dirs ending -agent, plus extras if present: "
                          + ", ".join(EXTRA_AGENTS),
        "agents_found": len(agents),
        "with_tests": sum(1 for a in agents if a.get("has_tests")),
        "with_readme": sum(1 for a in agents if a.get("has_readme")),
        "with_system_prompt": sum(1 for a in agents
                                  if a.get("has_system_prompt")),
        "with_zip": sum(1 for a in agents if a["zip"]["available"]),
        "with_env_file": sum(1 for a in agents if a.get("has_env_file")),
        "agents": agents,
    }
