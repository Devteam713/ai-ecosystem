"""Fleet supervision + training cycle (Erik standing order, 2026-12-24).

Constantly build, learn, train all agents; always supervise all teams.
Honest mechanism: feedback-driven adaptation, NOT ML/neural training.

One cycle:
 1. Registry: discover fleet (index/org), register every agent in the
    Agent Learning Core fleet registry (missing registrations = gap, fixed).
 2. Supervision: health per agent/team/department from last sandbox
    results + learning state (experiences, lessons, drift, curriculum due).
 3. Training: run sandbox scenario battery on a rotating shard (daily,
    1/7 of fleet + any prior failures + high retest_priority) or the full
    fleet (weekly). Outcomes recorded as experiences with feedback =
    scenario pass rate mapped to [-1, 1]; lessons extracted from failures;
    bounded adaptation of `retest_priority` (good feedback lowers it,
    failures raise it) with full audit; drift checked; curriculum task
    completed/rescheduled.
 4. Gap scan: named gaps (failures, unregistered, no learning wiring,
    N/A file-input coverage, stale = no experience in 14d). Failures
    become fix tasks in the report; nothing is faked as improved.

Hard limits: local only, no network/accounts/secrets, no sends/posts,
no live trading, paper/defensive boundaries unchanged. This module
never modifies agent code; fixes are built by the scheduled agent run
and pushed to Devteam713/ai-ecosystem under Erik's standing approval.

Usage:
  python3 -m supervision.cycle --mode daily|weekly|full [--dry-run]
Run from ~/workspace/agent-sandbox.
"""
from __future__ import annotations

import argparse
import concurrent.futures
import datetime
import json
import os
import sys
from collections import Counter, defaultdict

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))  # agent-sandbox/
WORKSPACE = os.path.expanduser("~/workspace")
LEARNCORE_HOME = os.path.join(WORKSPACE, "agent-learning-core", "fleet-state")
# Canonical synced roster (see fleet/README.md); a stale stage dir here
# regressed discovery to 106 vs the 132-agent repo fleet (2026-12-26).
INDEX = os.path.join(HERE, "fleet", "AGENTS_INDEX.md")
ORG = os.path.join(HERE, "fleet", "ORG_CHART.md")
REPORTS = os.path.join(HERE, "supervision", "reports")
STATE = os.path.join(HERE, "supervision", "state")

sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(WORKSPACE, "agent-learning-core"))

from sandbox.discovery import discover          # noqa: E402
from sandbox.scenarios import run_battery       # noqa: E402
from learncore.adaptation import adapt, define_param, read_params  # noqa: E402
from learncore.curriculum import add_task, complete_task, due_tasks  # noqa: E402
from learncore.drift import detect_drift        # noqa: E402
from learncore.experience import log_experience, read_experiences  # noqa: E402
from learncore.fleet import read_fleet, register_agent  # noqa: E402
from learncore.lessons import extract_lessons, read_lessons  # noqa: E402

PARAM = "retest_priority"


def feedback_from(results):
    """Scenario outcomes -> feedback in [-1,1]; N/A excluded, never counted
    as pass or fail. No applicable scenarios -> 0.0 (no evidence)."""
    applicable = [r for r in results if r["status"] != "not_applicable"]
    if not applicable:
        return 0.0, "partial"
    passed = sum(1 for r in applicable if r["status"] == "pass")
    rate = passed / len(applicable)
    outcome = "success" if rate == 1.0 else ("fail" if rate < 0.5 else "partial")
    return round(2 * rate - 1, 4), outcome


def select_shard(agents, mode, prior_results, today=None):
    """Daily: deterministic 1/7 rotation + prior failures. Weekly/full: all."""
    if mode in ("weekly", "full"):
        return list(agents)
    today = today or datetime.date.today()
    shard = today.toordinal() % 7
    ordered = sorted(agents, key=lambda a: a.name)
    picked = [a for i, a in enumerate(ordered) if i % 7 == shard]
    picked_names = {a.name for a in picked}
    for a in ordered:  # prior failures always retested, never rotated away
        if a.name not in picked_names and any(
                r["status"] == "fail"
                for r in prior_results.get(a.name, [])):
            picked.append(a)
    return picked


def ensure_param(agent_name):
    params = read_params(LEARNCORE_HOME, agent_name)
    if PARAM not in params.get("params", {}):
        define_param(LEARNCORE_HOME, agent_name, PARAM, value=0.5,
                     minimum=0.0, maximum=1.0, step=0.1, direction=-1)


def train_agent(agent, mode):
    results = run_battery(agent)
    counts = Counter(r["status"] for r in results)
    feedback, outcome = feedback_from(results)
    fails = [r for r in results if r["status"] == "fail"]
    log_experience(
        LEARNCORE_HOME, agent.name,
        task=f"supervision-{mode}-sandbox-battery",
        outcome=outcome, feedback=feedback,
        notes=("; ".join(f"{r['scenario']}: {r['evidence']}" for r in fails)
               or f"{counts['pass']} pass, {counts['not_applicable']} n/a"),
        metrics={"pass": counts["pass"], "fail": counts["fail"],
                 "not_applicable": counts["not_applicable"]})
    lessons = extract_lessons(LEARNCORE_HOME, agent.name)
    ensure_param(agent.name)
    adaptation = adapt(LEARNCORE_HOME, agent.name, window=5,
                       reason=f"supervision {mode} cycle feedback")
    task = add_task(LEARNCORE_HOME, agent.name,
                    "sandbox scenario battery", suite="supervision",
                    interval_days=7.0)
    complete_task(LEARNCORE_HOME, agent.name, task["id"], outcome)
    drift = detect_drift(LEARNCORE_HOME, agent.name)
    priority = read_params(LEARNCORE_HOME, agent.name)["params"][PARAM]["value"]
    return {"agent": agent.name, "department": agent.department,
            "team": agent.team, "counts": dict(counts),
            "feedback": feedback, "outcome": outcome,
            "failures": fails,
            "lessons_created": len(lessons["created"]),
            "adaptation": adaptation.get("status"),
            "retest_priority": priority,
            "drift": drift.get("status") or drift.get("verdict") or str(drift)[:60]}


def health_snapshot(agents, prior_results):
    rows = []
    now = datetime.datetime.now(datetime.timezone.utc)
    for a in agents:
        exps = read_experiences(LEARNCORE_HOME, a.name)
        last = exps[-1]["timestamp"] if exps else None
        stale = True
        if last:
            try:
                stale = (now - datetime.datetime.fromisoformat(last)).days > 14
            except ValueError:
                stale = True
        prior = prior_results.get(a.name, [])
        rows.append({
            "agent": a.name, "department": a.department, "team": a.team,
            "experiences": len(exps),
            "mean_feedback": (round(sum(e["feedback"] for e in exps) / len(exps), 3)
                              if exps else None),
            "lessons": len(read_lessons(LEARNCORE_HOME, a.name)),
            "curriculum_due": len(due_tasks(LEARNCORE_HOME, a.name)),
            "last_experience": last, "stale": stale,
            "prior_fail": sum(1 for r in prior if r["status"] == "fail"),
            "prior_na": sum(1 for r in prior if r["status"] == "not_applicable"),
            "has_learning": a.has_learning})
    return rows


def rollup(rows, key):
    groups = defaultdict(list)
    for r in rows:
        groups[r[key] or "(no team)"].append(r)
    out = {}
    for name, members in sorted(groups.items()):
        fb = [m["mean_feedback"] for m in members
              if m["mean_feedback"] is not None]
        out[name] = {
            "agents": len(members),
            "healthy": sum(1 for m in members
                           if not m["stale"] and m["prior_fail"] == 0),
            "stale": sum(1 for m in members if m["stale"]),
            "prior_failures": sum(m["prior_fail"] for m in members),
            "mean_feedback": round(sum(fb) / len(fb), 3) if fb else None}
    return out


def run_cycle(mode="daily", dry_run=False, workers=6):
    agents = discover(WORKSPACE, INDEX, ORG)
    prior = {}
    results_path = os.path.join(HERE, "results.json")
    prior_agents = 0
    if os.path.exists(results_path):
        payload = json.load(open(results_path))
        prior = payload.get("results", {})
        prior_agents = payload.get("agents_tested", 0) or 0
    # Regression guard: stale discovery (106 vs 132, 2026-12-26) must
    # fail loudly, never train/report/feed a shrunken fleet.
    if prior_agents and len(agents) < prior_agents:
        raise SystemExit(
            f"REFUSING supervision cycle: discovered {len(agents)} "
            f"agents < {prior_agents} in results.json — sync "
            f"fleet/AGENTS_INDEX.md + ORG_CHART.md with the repo "
            f"roster before running")

    # 1. Registry consolidation (gap: agents missing from fleet registry)
    registered = {a["name"] for a in read_fleet(LEARNCORE_HOME)}
    newly = []
    for a in agents:
        if a.name not in registered:
            newly.append(a.name)
            if not dry_run:
                register_agent(LEARNCORE_HOME, a.name, a.path)

    # 2. Supervision snapshot (all teams, every cycle)
    health = health_snapshot(agents, prior)

    # 3. Training shard
    shard = select_shard(agents, mode, prior)
    trained = []
    if not dry_run:
        with concurrent.futures.ThreadPoolExecutor(max_workers=workers) as ex:
            futs = {ex.submit(train_agent, a, mode): a for a in shard}
            for fut in concurrent.futures.as_completed(futs):
                try:
                    trained.append(fut.result())
                except Exception as exc:  # visible, never fatal/silent
                    trained.append({"agent": futs[fut].name,
                                    "outcome": "harness_error",
                                    "failures": [{"scenario": "harness",
                                                  "evidence": f"{type(exc).__name__}: {exc}"}],
                                    "counts": {}, "feedback": None})
        trained.sort(key=lambda t: t["agent"])

    # 4. Gaps
    gaps = []
    if newly:
        gaps.append(f"{len(newly)} agents were missing from the learning "
                    f"fleet registry — registered this cycle: "
                    + ", ".join(sorted(newly)))
    for t in trained:
        for f in t.get("failures", []):
            gaps.append(f"FIX TASK {t['agent']} / {f['scenario']}: {f['evidence']}")
    na_agents = [r["agent"] for r in health if r["prior_na"] > 0]
    if na_agents:
        gaps.append(f"{len(na_agents)} agents have N/A scenario coverage "
                    f"(no documented file-input command): "
                    + ", ".join(sorted(na_agents)))
    stale = [r["agent"] for r in health if r["stale"]]
    if stale and mode != "daily":
        gaps.append(f"{len(stale)} agents stale (no experience >14d)")

    stamp = datetime.datetime.now().strftime("%Y-%m-%d-%H%M")
    summary = {
        "cycle": stamp, "mode": mode, "dry_run": dry_run,
        "fleet_agents": len(agents),
        "teams": len({a.team for a in agents if a.team}),
        "departments": rollup(health, "department"),
        "team_health": rollup([r for r in health if r["team"]], "team"),
        "newly_registered": sorted(newly),
        "trained": len(trained),
        "training_outcomes": dict(Counter(t["outcome"] for t in trained)),
        "scenario_totals": dict(sum((Counter(t["counts"]) for t in trained),
                                    Counter())),
        "lessons_created": sum(t.get("lessons_created", 0) for t in trained),
        "gaps": gaps,
        "trained_detail": trained,
    }
    if not dry_run:
        os.makedirs(REPORTS, exist_ok=True)
        os.makedirs(STATE, exist_ok=True)
        with open(os.path.join(STATE, f"cycle-{stamp}-{mode}.json"), "w") as fh:
            json.dump(summary, fh, indent=1)
        with open(os.path.join(REPORTS, "SUPERVISION_LATEST.md"), "w") as fh:
            fh.write(render(summary))
        with open(os.path.join(REPORTS, f"supervision-{stamp}-{mode}.md"), "w") as fh:
            fh.write(render(summary))
    return summary


def render(s):
    lines = [f"# Fleet Supervision — {s['cycle']} ({s['mode']})", "",
             "Feedback-driven adaptation, not ML. Local sandbox evidence only.",
             "",
             f"- Fleet: **{s['fleet_agents']} agents, {s['teams']} teams**",
             f"- Trained this cycle: **{s['trained']}** "
             f"({s['training_outcomes']}); scenarios {s['scenario_totals']}",
             f"- Lessons created: {s['lessons_created']}; "
             f"newly registered: {len(s['newly_registered'])}", "",
             "## Departments", "",
             "| Department | Agents | Healthy | Stale | Prior fails | Mean feedback |",
             "|---|---|---|---|---|---|"]
    for name, d in s["departments"].items():
        lines.append(f"| {name} | {d['agents']} | {d['healthy']} | {d['stale']} "
                     f"| {d['prior_failures']} | {d['mean_feedback']} |")
    lines += ["", "## Teams", "",
              "| Team | Agents | Healthy | Stale | Prior fails | Mean feedback |",
              "|---|---|---|---|---|---|"]
    for name, d in s["team_health"].items():
        lines.append(f"| {name} | {d['agents']} | {d['healthy']} | {d['stale']} "
                     f"| {d['prior_failures']} | {d['mean_feedback']} |")
    lines += ["", "## Gaps / fix tasks", ""]
    lines += [f"- {g}" for g in s["gaps"]] or ["- none"]
    lines += ["", "## Trained this cycle", "",
              "| Agent | Outcome | Feedback | Pass/Fail/N-A | Retest priority | Drift |",
              "|---|---|---|---|---|---|"]
    for t in s["trained_detail"]:
        c = t.get("counts", {})
        lines.append(f"| {t['agent']} | {t['outcome']} | {t.get('feedback')} "
                     f"| {c.get('pass',0)}/{c.get('fail',0)}/{c.get('not_applicable',0)} "
                     f"| {t.get('retest_priority')} | {t.get('drift')} |")
    return "\n".join(lines) + "\n"


def main(argv=None):
    p = argparse.ArgumentParser(prog="supervision.cycle")
    p.add_argument("--mode", choices=["daily", "weekly", "full"],
                   default="daily")
    p.add_argument("--dry-run", action="store_true")
    p.add_argument("--workers", type=int, default=6)
    args = p.parse_args(argv)
    s = run_cycle(args.mode, args.dry_run, args.workers)
    print(json.dumps({k: s[k] for k in
                      ("cycle", "mode", "fleet_agents", "teams", "trained",
                       "training_outcomes", "scenario_totals",
                       "lessons_created", "newly_registered", "gaps")},
                     indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
