"""Fleet registry: register agents (name, path) and aggregate status.

Registration only records where an agent lives; learncore never imports,
runs, or modifies the registered agent's code.
"""
from __future__ import annotations

from pathlib import Path

from .adaptation import read_audit, read_params
from .curriculum import due_tasks, read_curriculum
from .drift import detect_drift
from .experience import read_experiences, summarize
from .lessons import read_lessons
from .store import (now_iso, read_json, resolve_home, validate_agent,
                    write_json)


def _fleet_path(home):
    return resolve_home(home) / "fleet.json"


def read_fleet(home) -> list[dict]:
    data = read_json(_fleet_path(home), {"agents": []})
    return data.get("agents", []) if isinstance(data, dict) else data


def register_agent(home, name: str, path: str) -> dict:
    validate_agent(name)
    agents = read_fleet(home)
    for entry in agents:
        if entry["name"] == name:
            entry["path"] = str(path)
            entry["updated_at"] = now_iso()
            write_json(_fleet_path(home), {"agents": agents})
            return entry
    entry = {"name": name, "path": str(path), "registered_at": now_iso()}
    agents.append(entry)
    write_json(_fleet_path(home), {"agents": agents})
    return entry


def known_agents(home) -> list[str]:
    """Registered agents plus any agent with data on disk."""
    names = [a["name"] for a in read_fleet(home)]
    agents_dir = resolve_home(home) / "agents"
    if agents_dir.exists():
        for child in sorted(agents_dir.iterdir()):
            if child.is_dir() and child.name not in names:
                names.append(child.name)
    return names


def agent_status(home, name: str, path: str | None = None) -> dict:
    experiences = read_experiences(home, name)
    audit = read_audit(home, name)
    params = read_params(home, name)
    # Fleet trend uses half the history (cap 10) so a 10-experience agent
    # still gets a baseline window instead of insufficient_data.
    drift = detect_drift(home, name,
                         window=min(10, max(1, len(experiences) // 2)))
    return {
        "name": name, "path": path,
        "experiences": len(experiences),
        "summary": summarize(experiences),
        "lessons": len(read_lessons(home, name)),
        "params": len(params["params"]), "rules": len(params["rules"]),
        "feedback_trend": {"drift_status": drift["status"],
                           "delta_feedback": drift["delta_feedback"]},
        "last_training": audit[-1]["timestamp"] if audit else None,
        "adaptation_evaluations": len(audit),
        "curriculum_tasks": len(read_curriculum(home, name)),
        "curriculum_due": len(due_tasks(home, name)),
        "last_experience": experiences[-1]["timestamp"] if experiences else None,
    }


def fleet_status(home) -> dict:
    registered = {a["name"]: a.get("path") for a in read_fleet(home)}
    agents = [agent_status(home, name, registered.get(name))
              for name in known_agents(home)]
    return {
        "agents": agents, "agent_count": len(agents),
        "totals": {
            "experiences": sum(a["experiences"] for a in agents),
            "lessons": sum(a["lessons"] for a in agents),
            "flagged_drift": [a["name"] for a in agents
                              if a["feedback_trend"]["drift_status"]
                              == "degradation"],
        },
    }
