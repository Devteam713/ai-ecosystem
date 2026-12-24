"""Release Engineering core: planning/records over SUPPLIED data only.

SAFETY: executes NO releases, deploys or rollbacks - every gate result
carries executed:false. Rollback gate requires a NAMED approver.
Missing data -> unavailable, never invented.
"""
from __future__ import annotations
import json, re
from datetime import date, timedelta
from pathlib import Path
from .secrets_guard import scan_record

class ReleaseError(ValueError): pass
ROLLBACK_STEPS = ("trigger_confirmed", "previous_version_identified", "data_compatibility_checked",
                  "comms_drafted", "approver_named", "post_rollback_verification_planned")
READINESS = {"tests_pass": 25, "changelog_ready": 10, "rollback_plan": 20,
             "monitoring_ready": 15, "docs_updated": 10, "approver_named": 20}
_SEMVER = re.compile(r"^v?(\d+)\.(\d+)\.(\d+)(?:-([0-9A-Za-z.-]+))?$")
_CATEGORIES = {"feat": "Features", "fix": "Fixes", "perf": "Performance",
               "docs": "Documentation", "refactor": "Refactors", "test": "Tests",
               "chore": "Chores", "security": "Security"}

def empty_store(): return {"label": None, "releases": [], "rollback_gates": [], "readiness_runs": []}
def load_store(path):
    p = Path(path)
    if not p.exists(): raise ReleaseError(f"store not found: {path} (create one with `add`, or run `demo`)")
    try: data = json.loads(p.read_text(encoding="utf-8"))
    except json.JSONDecodeError as e: raise ReleaseError(f"invalid JSON in {path}: {e}") from e
    if not isinstance(data, dict): raise ReleaseError("store must be a JSON object")
    s = empty_store(); s.update({k: data.get(k, v) for k, v in s.items()}); return s
def save_store(path, store): Path(path).write_text(json.dumps(store, indent=2) + "\n", encoding="utf-8")
def _next_id(items, prefix):
    nums = [int(m.group(1)) for it in items if (m := re.match(rf"^{prefix}-(\d+)$", str(it.get("id", ""))))]
    return f"{prefix}-{(max(nums)+1) if nums else 1}"
def _req(v, name):
    if v is None or (isinstance(v, str) and not v.strip()): raise ReleaseError(f"{name} is required")
    return v
def _date(v, name):
    try: return date.fromisoformat(str(v))
    except ValueError: raise ReleaseError(f"{name} must be YYYY-MM-DD, got {v!r}")

def parse_semver(v) -> dict:
    m = _SEMVER.match(str(v).strip())
    if not m: raise ReleaseError(f"not a semantic version (MAJOR.MINOR.PATCH[-pre]): {v!r}")
    return {"major": int(m.group(1)), "minor": int(m.group(2)), "patch": int(m.group(3)),
            "prerelease": m.group(4)}
def bump_semver(v, kind) -> str:
    p = parse_semver(v)
    if kind == "major": p.update(major=p["major"] + 1, minor=0, patch=0)
    elif kind == "minor": p.update(minor=p["minor"] + 1, patch=0)
    elif kind == "patch": p.update(patch=p["patch"] + 1)
    else: raise ReleaseError("bump kind must be major|minor|patch")
    return f"{p['major']}.{p['minor']}.{p['patch']}"
def compare_semver(a, b) -> int:
    pa, pb = parse_semver(a), parse_semver(b)
    ka = (pa["major"], pa["minor"], pa["patch"], 0 if pa["prerelease"] else 1)
    kb = (pb["major"], pb["minor"], pb["patch"], 0 if pb["prerelease"] else 1)
    return (ka > kb) - (ka < kb)

def release_train(start, cadence_weeks=2, count=6, name="train") -> dict:
    start = _date(start, "start")
    if cadence_weeks <= 0 or count <= 0: raise ReleaseError("cadence_weeks and count must be > 0")
    trains = []
    for i in range(count):
        cut = start + timedelta(weeks=cadence_weeks * i)
        trains.append({"train": f"{name}-{i+1}", "code_freeze": (cut - timedelta(days=2)).isoformat(),
                       "release_date": cut.isoformat()})
    return {"name": name, "cadence_weeks": cadence_weeks, "trains": trains,
            "executed": False, "note": "schedule only; no release was cut or deployed"}

def add_release(store, version, train=None, planned_date=None, owner=None, status="planned"):
    parse_semver(version)
    if status not in ("planned", "frozen", "released", "rolled_back", "cancelled"):
        raise ReleaseError("status must be planned|frozen|released|rolled_back|cancelled")
    if planned_date: _date(planned_date, "planned_date")
    if any(r["version"] == version for r in store["releases"]):
        raise ReleaseError(f"release already recorded: {version}")
    rec = {"id": _next_id(store["releases"], "REL"), "version": version,
           "train": train or "unavailable", "planned_date": planned_date,
           "owner": owner or "unavailable", "status": status}
    scan_record(rec); store["releases"].append(rec); return rec

def build_changelog(version, entries, on=None) -> dict:
    """entries: conventional-commit style strings 'feat: ...' / 'fix(scope): ...'
    or plain lines (grouped under Other). Breaking: 'feat!:' or 'BREAKING:'."""
    parse_semver(version)
    groups, breaking = {}, []
    for e in entries:
        e = str(e).strip()
        if not e: continue
        scan_record(e, where="changelog entry")
        m = re.match(r"^(\w+)(\([^)]*\))?(!)?:\s*(.+)$", e)
        if e.upper().startswith("BREAKING:"):
            breaking.append(e.split(":", 1)[1].strip()); continue
        if m and m.group(1).lower() in _CATEGORIES:
            groups.setdefault(_CATEGORIES[m.group(1).lower()], []).append(m.group(4).strip())
            if m.group(3): breaking.append(m.group(4).strip())
        else:
            groups.setdefault("Other", []).append(e)
    if not groups and not breaking:
        return {"version": version, "status": "unavailable", "reason": "no changelog entries supplied",
                "markdown": None}
    lines = [f"## {version}" + (f" — {on}" if on else ""), ""]
    if breaking:
        lines += ["### Breaking changes"] + [f"- {b}" for b in breaking] + [""]
    for cat in list(_CATEGORIES.values()) + ["Other"]:
        if cat in groups:
            lines += [f"### {cat}"] + [f"- {x}" for x in groups[cat]] + [""]
    return {"version": version, "status": "ok", "groups": groups, "breaking": breaking,
            "suggested_bump": "major" if breaking else "minor" if "Features" in groups else "patch",
            "markdown": "\n".join(lines).rstrip() + "\n"}

def rollback_gate(passed, approver=None, version=None) -> dict:
    """Checklist gate ONLY. Requires a named approver; executed is always False."""
    passed = list(passed or [])
    unknown = [s for s in passed if s not in ROLLBACK_STEPS]
    if unknown: raise ReleaseError(f"unknown rollback steps: {unknown} (valid: {list(ROLLBACK_STEPS)})")
    blockers = [s for s in ROLLBACK_STEPS if s not in passed]
    if not approver or not str(approver).strip():
        if "approver_named" not in blockers: blockers.append("approver_named")
        approver_out = "unavailable (named approver required)"
    else:
        scan_record(str(approver), where="approver"); approver_out = approver
    return {"version": version or "unavailable", "approver": approver_out,
            "passed": passed, "blockers": blockers,
            "gate": "GO" if not blockers else "NO-GO", "executed": False,
            "note": "gate decision only - this agent executes no rollback; a human performs it with approved tooling"}

def readiness(passed, version=None) -> dict:
    passed = list(passed or [])
    unknown = [s for s in passed if s not in READINESS]
    if unknown: raise ReleaseError(f"unknown readiness checks: {unknown} (valid: {list(READINESS)})")
    score = sum(READINESS[s] for s in set(passed))
    missing = [s for s in READINESS if s not in passed]
    return {"version": version or "unavailable", "score": score, "max_score": 100,
            "passed": sorted(set(passed)), "missing": missing,
            "verdict": "ready" if score >= 90 else "nearly_ready" if score >= 70 else "not_ready",
            "weights": READINESS, "executed": False,
            "label": "weighted checklist score from operator-reported checks - not a quality guarantee"}
