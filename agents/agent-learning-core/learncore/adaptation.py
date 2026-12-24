"""Adaptation: bounded, gradient-free parameter / rule-weight updates.

Update rule (the whole "learning" mechanism, stated plainly):

    value += direction * step * mean_feedback      then clamp to [min, max]

mean_feedback is over the most recent `window` experiences. This is NOT
machine learning and NOT neural training: no model, no gradients, no
generalization. It is a bounded knob-turner driven by recorded feedback,
with every evaluation written to an append-only audit trail.

`direction` (+1 default, or -1) exists because some knobs should move
down when feedback is good (e.g. verbosity, retry count). Choosing the
direction is the operator's call; the code cannot infer it.
"""
from __future__ import annotations

from .experience import read_experiences
from .store import (LearnCoreError, agent_dir, append_jsonl, ensure_agent_dir,
                    now_iso, read_json, read_jsonl, write_json)

KINDS = ("param", "rule")


def _params_path(home, agent):
    return agent_dir(home, agent) / "params.json"


def read_params(home, agent: str) -> dict:
    data = read_json(_params_path(home, agent), {"params": {}, "rules": {}})
    data.setdefault("params", {})
    data.setdefault("rules", {})
    return data


def _save_params(home, agent, data):
    ensure_agent_dir(home, agent)
    write_json(_params_path(home, agent), data)


def define_param(home, agent: str, name: str, value: float, minimum: float,
                 maximum: float, step: float, kind: str = "param",
                 direction: int = 1) -> dict:
    if kind not in KINDS:
        raise LearnCoreError(f"kind must be one of {KINDS}")
    if not str(name).strip():
        raise LearnCoreError("parameter name must be non-empty")
    value, minimum, maximum, step = map(float, (value, minimum, maximum, step))
    if minimum > maximum:
        raise LearnCoreError(f"min {minimum} > max {maximum} for {name!r}")
    if step <= 0:
        raise LearnCoreError("step must be > 0")
    if direction not in (1, -1):
        raise LearnCoreError("direction must be +1 or -1")
    if not minimum <= value <= maximum:
        raise LearnCoreError(
            f"value {value} outside bounds [{minimum}, {maximum}] for {name!r}")
    data = read_params(home, agent)
    entry = {"name": name, "kind": kind, "value": value, "min": minimum,
             "max": maximum, "step": step, "direction": direction}
    if kind == "rule":
        entry["weight"] = value  # alias: rule weights are values too
    data["params" if kind == "param" else "rules"][name] = entry
    _save_params(home, agent, data)
    return entry


def read_audit(home, agent: str) -> list[dict]:
    return read_jsonl(agent_dir(home, agent) / "adaptation_audit.jsonl")


def adapt(home, agent: str, window: int = 20,
          mean_feedback: float | None = None, reason: str = "") -> dict:
    """One bounded update pass over all params + rule weights.

    mean_feedback is computed from the last `window` experiences unless
    explicitly supplied. Every param evaluated gets an audit entry,
    including no-change (zero feedback) and clamped cases.
    """
    if window < 1:
        raise LearnCoreError("window must be >= 1")
    data = read_params(home, agent)
    entries = list(data["params"].values()) + list(data["rules"].values())
    if not entries:
        return {"agent": agent, "status": "no_params_defined", "changes": [],
                "mean_feedback": None,
                "reason": "define a param/rule first (adapt --define ...)"}
    if mean_feedback is None:
        recent = read_experiences(home, agent)[-window:]
        if not recent:
            return {"agent": agent, "status": "no_experiences", "changes": [],
                    "mean_feedback": None,
                    "reason": "log experiences/feedback before adapting"}
        mean_feedback = sum(e["feedback"] for e in recent) / len(recent)
        n = len(recent)
    else:
        mean_feedback = float(mean_feedback)
        if not -1.0 <= mean_feedback <= 1.0:
            raise LearnCoreError("mean_feedback must be in [-1, 1]")
        n = 0
    changes = []
    for entry in entries:
        old = entry["value"]
        raw = old + entry.get("direction", 1) * entry["step"] * mean_feedback
        new = min(entry["max"], max(entry["min"], raw))
        entry["value"] = round(new, 6)
        if entry["kind"] == "rule":
            entry["weight"] = entry["value"]
        audit = {
            "timestamp": now_iso(), "agent": agent, "name": entry["name"],
            "kind": entry["kind"], "old": old, "new": entry["value"],
            "delta": round(entry["value"] - old, 6),
            "mean_feedback": round(mean_feedback, 4), "window": window,
            "experiences_used": n, "step": entry["step"],
            "direction": entry.get("direction", 1),
            "bounds": [entry["min"], entry["max"]],
            "clamped": raw != new, "changed": entry["value"] != old,
            "reason": reason or
                f"bounded update: value += direction*step*mean_feedback "
                f"over last {n} experience(s)",
        }
        append_jsonl(ensure_agent_dir(home, agent) /
                     "adaptation_audit.jsonl", audit)
        changes.append(audit)
    _save_params(home, agent, data)
    return {"agent": agent, "status": "adapted",
            "mean_feedback": round(mean_feedback, 4),
            "experiences_used": n, "changes": changes, "params": data}
