"""Engineering/DevOps core: repo health scan, incidents/postmortems,
deploy checklist, tech-debt register, dependency-manifest audit (heuristic),
on-call rotation. Read-only analysis + JSON store records.

SAFETY INVARIANT: this package executes NO infrastructure changes. It never
deploys, restarts, rolls back, SSHes, or calls a cloud/CI API. It reads
local files and writes only its own JSON store / report files when asked.
Missing input -> unavailable with a reason, never invented. Dependency
findings are heuristics about pinning patterns, NOT live CVE claims.
"""
from __future__ import annotations

import json
import re
from datetime import date, timedelta
from pathlib import Path

SEVERITIES = ("sev1", "sev2", "sev3", "sev4")
INCIDENT_STATUSES = ("open", "mitigated", "resolved")
SKIP_DIRS = {".git", "__pycache__", "node_modules", ".venv", "venv",
             ".next", "dist", "build", ".tox", ".mypy_cache"}
TEXT_EXTS = {".py", ".js", ".ts", ".tsx", ".jsx", ".md", ".txt", ".yml",
             ".yaml", ".json", ".toml", ".cfg", ".ini", ".sh", ".rb", ".go",
             ".java", ".rs", ".php", ".html", ".css"}
CI_FILES = (".gitlab-ci.yml", "Jenkinsfile", "azure-pipelines.yml",
            ".travis.yml", "bitbucket-pipelines.yml")


class EngError(ValueError):
    pass


# ---------------------------------------------------------------- store
def empty_store() -> dict:
    return {"label": None, "incidents": [], "tech_debt": [],
            "checklist_runs": []}


def load_store(path) -> dict:
    p = Path(path)
    if not p.exists():
        raise EngError(f"store not found: {path} (create one with `add`, "
                       "or run `demo` for the synthetic sample)")
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
    except json.JSONDecodeError as e:
        raise EngError(f"invalid JSON in {path}: {e}") from e
    if not isinstance(data, dict):
        raise EngError("store must be a JSON object")
    store = empty_store()
    store.update({k: data.get(k, v) for k, v in store.items()})
    return store


def save_store(path, store) -> None:
    Path(path).write_text(json.dumps(store, indent=2) + "\n", encoding="utf-8")


def _next_id(items, prefix):
    nums = [int(m.group(1)) for it in items
            if (m := re.match(rf"^{prefix}-(\d+)$", str(it.get("id", ""))))]
    return f"{prefix}-{(max(nums) + 1) if nums else 1}"


def _require(v, name):
    if v is None or (isinstance(v, str) and not v.strip()):
        raise EngError(f"{name} is required")
    return v


# ---------------------------------------------------------------- repo scan
def _is_test_file(rel: Path) -> bool:
    name = rel.name.lower()
    if name.startswith("test_") or name.endswith("_test.py"):
        return True
    if re.search(r"\.(test|spec)\.(js|ts|jsx|tsx)$", name):
        return True
    return "tests" in rel.parts or "test" in rel.parts


def scan_repo(path) -> dict:
    """Read-only health scan of a local directory."""
    root = Path(path)
    if not root.is_dir():
        raise EngError(f"not a directory: {path}")
    files, test_files, todo, fixme, hack = [], [], 0, 0, 0
    todo_locations, ext_counts = [], {}
    for p in sorted(root.rglob("*")):
        if any(part in SKIP_DIRS for part in p.relative_to(root).parts):
            continue
        if not p.is_file():
            continue
        rel = p.relative_to(root)
        files.append(str(rel))
        if p.suffix:
            ext_counts[p.suffix.lower()] = ext_counts.get(p.suffix.lower(), 0) + 1
        if _is_test_file(rel):
            test_files.append(str(rel))
        if p.suffix.lower() in TEXT_EXTS and p.stat().st_size <= 1_000_000:
            try:
                text = p.read_text(encoding="utf-8", errors="ignore")
            except OSError:
                continue
            for n, line in enumerate(text.splitlines(), 1):
                for marker in ("TODO", "FIXME", "HACK"):
                    if marker in line:
                        if marker == "TODO":
                            todo += 1
                        elif marker == "FIXME":
                            fixme += 1
                        else:
                            hack += 1
                        if len(todo_locations) < 20:
                            todo_locations.append(
                                {"file": str(rel), "line": n, "marker": marker})
    names = {Path(f).name.lower() for f in files}
    workflows = [f for f in files
                 if f.startswith(".github/workflows/")
                 and f.endswith((".yml", ".yaml"))]
    ci_files = [f for f in files if Path(f).name in CI_FILES]
    manifests = [f for f in files if Path(f).name in
                 ("requirements.txt", "package.json", "pyproject.toml",
                  "Pipfile", "go.mod", "Cargo.toml", "Gemfile")]
    checks = {
        "readme": any(n.startswith("readme") for n in names),
        "license": any(n.startswith(("license", "licence", "copying"))
                       for n in names),
        "ci_workflows": bool(workflows or ci_files),
        "tests_present": bool(test_files),
        "dependency_manifest": bool(manifests),
        "gitignore": ".gitignore" in names,
    }
    # Heuristic score, labeled as such: 1 point per check, no hidden weights.
    score = sum(checks.values())
    return {
        "path": str(root), "read_only": True, "file_count": len(files),
        "test_file_count": len(test_files), "test_files": test_files[:50],
        "ci_workflows": workflows, "ci_files": ci_files,
        "manifests": manifests, "checks": checks,
        "health_score": {"value": score, "max": len(checks),
                         "method": "heuristic: 1 point per presence check "
                                   "(readme/license/CI/tests/manifest/.gitignore); "
                                   "presence is not quality"},
        "markers": {"TODO": todo, "FIXME": fixme, "HACK": hack,
                    "locations_capped_at_20": todo_locations},
        "extensions": dict(sorted(ext_counts.items(),
                                  key=lambda kv: -kv[1])),
        "missing": [k for k, v in checks.items() if not v],
    }


# ---------------------------------------------------------------- incidents
def add_incident(store, title, severity="sev3", status="open", summary=None,
                 timeline=None, root_cause=None, action_items=None,
                 incident_id=None) -> dict:
    _require(title, "title")
    if severity not in SEVERITIES:
        raise EngError(f"severity must be one of {SEVERITIES}")
    if status not in INCIDENT_STATUSES:
        raise EngError(f"status must be one of {INCIDENT_STATUSES}")
    inc = {"id": incident_id or _next_id(store["incidents"], "INC"),
           "title": title, "severity": severity, "status": status,
           "summary": summary, "timeline": list(timeline or []),
           "root_cause": root_cause,
           "action_items": list(action_items or [])}
    if any(i["id"] == inc["id"] for i in store["incidents"]):
        raise EngError(f"duplicate incident id {inc['id']}")
    store["incidents"].append(inc)
    return inc


def postmortem(store, incident_id) -> dict:
    inc = next((i for i in store["incidents"] if i["id"] == incident_id), None)
    if inc is None:
        raise EngError(f"incident {incident_id} not in store "
                       f"(have: {[i['id'] for i in store['incidents']]})")
    L = [f"# Postmortem: {inc['title']} ({inc['id']})", "",
         f"- Severity: {inc['severity']}  Status: {inc['status']}",
         f"- Summary: {inc.get('summary') or 'unavailable (not recorded)'}",
         "", "## Timeline", ""]
    if inc.get("timeline"):
        for ev in inc["timeline"]:
            if isinstance(ev, dict):
                L.append(f"- {ev.get('time', 'time unavailable')}: "
                         f"{ev.get('event', 'event unavailable')}")
            else:
                L.append(f"- {ev}")
    else:
        L.append("- unavailable (no timeline recorded — fill from logs/chat, "
                 "do not reconstruct from memory alone)")
    L += ["", "## Root cause", "",
          inc.get("root_cause") or
          "unavailable (not yet determined — state the evidence when known)",
          "", "## Action items", ""]
    if inc.get("action_items"):
        for a in inc["action_items"]:
            if isinstance(a, dict):
                L.append(f"- [ ] {a.get('task', 'task unavailable')} "
                         f"(owner: {a.get('owner') or 'unassigned'}, "
                         f"due: {a.get('due') or 'unavailable'})")
            else:
                L.append(f"- [ ] {a}")
    else:
        L.append("- [ ] unavailable (no action items recorded yet)")
    L += ["", "## Lessons / what went well / what went poorly", "",
          "- unavailable (fill in during review; blameless, systems-focused)"]
    return {"incident": inc, "markdown": "\n".join(L) + "\n"}


# ---------------------------------------------------------------- checklist
DEFAULT_DEPLOY_STEPS = [
    ("tests_pass", "Test suite passes", True),
    ("changelog", "Changelog / release notes updated", False),
    ("backup", "Backup / snapshot taken (if stateful)", True),
    ("rollback_plan", "Rollback plan written and reachable", True),
    ("env_vars", "Required env vars/secrets present (names checked, values not printed)", True),
    ("monitoring", "Monitoring/alerts watching the deploy window", False),
    ("announce", "Stakeholders notified of deploy window", False),
]


def run_checklist(passed=(), failed=(), steps=None, store=None, label=None) -> dict:
    """Evaluate a deploy checklist. Records pass/fail as reported by the
    operator; it does not run the steps itself and changes nothing."""
    steps = steps or DEFAULT_DEPLOY_STEPS
    known = {s[0] for s in steps}
    unknown = (set(passed) | set(failed)) - known
    if unknown:
        raise EngError(f"unknown step(s) {sorted(unknown)}; known: {sorted(known)}")
    if set(passed) & set(failed):
        raise EngError("a step cannot be both passed and failed")
    rows = []
    for sid, desc, required in steps:
        state = ("pass" if sid in passed else
                 "fail" if sid in failed else "not_run")
        rows.append({"id": sid, "description": desc, "required": required,
                     "state": state})
    blockers = [r["id"] for r in rows if r["required"] and r["state"] != "pass"]
    gate = "GO" if not blockers else "NO-GO"
    run = {"label": label, "steps": rows, "gate": gate, "blockers": blockers,
           "note": "gate = all required steps reported pass; this tool did "
                   "not execute any step or deploy anything"}
    if store is not None:
        run["id"] = _next_id(store["checklist_runs"], "RUN")
        store["checklist_runs"].append(run)
    return run


# ---------------------------------------------------------------- tech debt
def add_debt(store, title, severity, effort, area=None, notes=None,
             debt_id=None) -> dict:
    _require(title, "title")
    if not (1 <= float(severity) <= 5):
        raise EngError("severity must be 1..5 (5 = most severe)")
    if float(effort) <= 0:
        raise EngError("effort must be > 0 (person-days by convention)")
    item = {"id": debt_id or _next_id(store["tech_debt"], "DEBT"),
            "title": title, "severity": severity, "effort": effort,
            "area": area, "notes": notes}
    if any(d["id"] == item["id"] for d in store["tech_debt"]):
        raise EngError(f"duplicate debt id {item['id']}")
    store["tech_debt"].append(item)
    return item


def debt_ranking(store) -> dict:
    ranked = []
    for d in store["tech_debt"]:
        # priority = severity^2 / effort: severe-and-cheap first.
        ranked.append({**d, "priority": round(float(d["severity"]) ** 2
                                              / float(d["effort"]), 2)})
    ranked.sort(key=lambda d: d["priority"], reverse=True)
    for n, d in enumerate(ranked, 1):
        d["rank"] = n
    return {"method": "priority = severity^2 / effort (severity 1..5, "
                      "effort person-days); a sorting aid, not a verdict",
            "ranked": ranked,
            "total_effort_person_days": sum(float(d["effort"])
                                            for d in store["tech_debt"])}


# ---------------------------------------------------------------- deps audit
def _audit_requirements(text):
    findings, deps = [], []
    for raw in text.splitlines():
        line = raw.split("#", 1)[0].strip() if not raw.strip().startswith("#") else ""
        if not line or line.startswith("-"):
            if line.startswith(("-e", "--editable")):
                findings.append({"package": line, "issue": "editable_install",
                                 "severity": "medium",
                                 "detail": "editable/VCS install — pin a released version for reproducible deploys (heuristic)"})
            continue
        m = re.match(r"^([A-Za-z0-9_.\-]+)\s*(.*)$", line)
        if not m:
            findings.append({"package": line, "issue": "unparseable_line",
                             "severity": "low", "detail": "could not parse (heuristic)"})
            continue
        name, spec = m.group(1), m.group(2).strip()
        deps.append({"name": name, "spec": spec or None})
        if re.search(r"(git\+|https?://|file:)", line):
            findings.append({"package": name, "issue": "direct_url",
                             "severity": "medium",
                             "detail": "direct URL/VCS dependency — verify source and pin a commit (heuristic)"})
        elif not spec:
            findings.append({"package": name, "issue": "unpinned",
                             "severity": "medium",
                             "detail": "no version constraint — builds are not reproducible (heuristic)"})
        elif "*" in spec:
            findings.append({"package": name, "issue": "wildcard",
                             "severity": "high",
                             "detail": f"wildcard spec {spec!r} accepts any matching release (heuristic)"})
        elif "==" not in spec and "~=" not in spec:
            findings.append({"package": name, "issue": "range_only",
                             "severity": "low",
                             "detail": f"range spec {spec!r} without an exact pin — resolved version can drift (heuristic)"})
    return deps, findings


def _audit_package_json(text):
    try:
        data = json.loads(text)
    except json.JSONDecodeError as e:
        raise EngError(f"invalid package.json: {e}") from e
    deps, findings = [], []
    for section in ("dependencies", "devDependencies"):
        for name, spec in sorted((data.get(section) or {}).items()):
            deps.append({"name": name, "spec": spec, "section": section})
            s = str(spec).strip()
            if s in ("*", "latest", "x", ""):
                findings.append({"package": name, "issue": "wildcard",
                                 "severity": "high",
                                 "detail": f"spec {s!r} accepts any release (heuristic)"})
            elif s.startswith(("^", "~", ">", "<")):
                findings.append({"package": name, "issue": "range_only",
                                 "severity": "low",
                                 "detail": f"range spec {s!r} — commit a lockfile to pin resolved versions (heuristic)"})
            if re.search(r"(git\+|https?://|file:|link:)", s):
                findings.append({"package": name, "issue": "direct_url",
                                 "severity": "medium",
                                 "detail": "direct URL/VCS/file dependency — verify source (heuristic)"})
    return deps, findings


def audit_manifest(path) -> dict:
    p = Path(path)
    if not p.is_file():
        raise EngError(f"manifest not found: {path}")
    text = p.read_text(encoding="utf-8", errors="ignore")
    if p.name == "package.json":
        deps, findings = _audit_package_json(text)
        kind = "package.json"
    elif p.name.startswith("requirements") and p.suffix == ".txt":
        deps, findings = _audit_requirements(text)
        kind = "requirements.txt"
    else:
        raise EngError(f"unsupported manifest {p.name}: audit supports "
                       "requirements.txt and package.json only")
    by_issue = {}
    for f in findings:
        by_issue[f["issue"]] = by_issue.get(f["issue"], 0) + 1
    return {"manifest": str(p), "kind": kind, "dependency_count": len(deps),
            "dependencies": deps, "findings": findings,
            "findings_by_issue": by_issue,
            "disclaimer": "HEURISTIC pinning-pattern checks only. This is "
                          "not a vulnerability scan and makes no live CVE "
                          "claims; run a real scanner (pip-audit / npm audit) "
                          "for known-vulnerability data."}


# ---------------------------------------------------------------- on-call
def oncall_rotation(members, start, weeks, shift_days=7, unavailable=None) -> dict:
    """Fair rotation: each shift goes to the eligible member with the fewest
    shifts so far (ties broken by listed order), avoiding back-to-back when
    someone else is eligible. unavailable: {member: [ISO dates]} — a member
    is skipped for a shift starting on/covering an unavailable date."""
    members = [m.strip() for m in members if str(m).strip()]
    if len(members) < 2:
        raise EngError("on-call rotation needs at least 2 members")
    if len(set(members)) != len(members):
        raise EngError("duplicate member names")
    if weeks < 1 or shift_days < 1:
        raise EngError("weeks and shift_days must be >= 1")
    try:
        start_date = date.fromisoformat(start)
    except (ValueError, TypeError) as e:
        raise EngError(f"start must be an ISO date YYYY-MM-DD, got {start!r}") from e
    unavailable = unavailable or {}
    unavail = {m: {date.fromisoformat(d) for d in unavailable.get(m, [])}
               for m in members}
    counts = {m: 0 for m in members}
    schedule, prev = [], None
    shifts = weeks * 7 // shift_days if (weeks * 7) % shift_days == 0 else \
        -(-weeks * 7 // shift_days)
    for i in range(shifts):
        s = start_date + timedelta(days=i * shift_days)
        e = s + timedelta(days=shift_days - 1)
        eligible = [m for m in members
                    if not any(s <= d <= e for d in unavail[m])]
        if not eligible:
            schedule.append({"shift": i + 1, "start": s.isoformat(),
                             "end": e.isoformat(), "on_call": None,
                             "available": False,
                             "reason": "every member marked unavailable"})
            prev = None
            continue
        pool = [m for m in eligible if m != prev] or eligible
        pick = min(pool, key=lambda m: (counts[m], members.index(m)))
        counts[pick] += 1
        prev = pick
        schedule.append({"shift": i + 1, "start": s.isoformat(),
                         "end": e.isoformat(), "on_call": pick,
                         "available": True})
    assigned = [c for c in counts.values()]
    return {"members": members, "start": start, "weeks": weeks,
            "shift_days": shift_days, "schedule": schedule,
            "shifts_per_member": counts,
            "fairness": {"max_minus_min": (max(assigned) - min(assigned))
                         if assigned else None,
                         "note": "0 or 1 is as fair as integer shifts allow, "
                                 "absent unavailability"}}
