"""Shared Problem-Solving Swarm board: schema, logic, validation.

Standard library only. No network, no subprocess. Data is supplied by
Erik / sibling swarm agents via the shared board JSON file; missing
data is reported as unavailable, never invented. Deterministic: same
board in, same result out (no clocks, no randomness).
"""
from __future__ import annotations

import hashlib
import math
import re

SECRET_RE = re.compile(
    r"(sk_live_|sk_test_|ghp_|github_pat_|AKIA[0-9A-Z]{16}|xox[bap]-|"
    r"-----BEGIN [A-Z ]*PRIVATE KEY-----|api[_-]?key\s*[:=]\s*\S+|"
    r"password\s*[:=]\s*\S+|bearer\s+[A-Za-z0-9._-]{16,}|"
    r"\b(?:0x)?[0-9a-fA-F]{64}\b|"
    r"(?:seed|mnemonic|private[_ ]?key)\s*[:=])", re.I)

STATUSES = ("todo", "doing", "done", "blocked")
AGENTS = ("swarm-coordinator-agent", "swarm-researcher-agent",
          "swarm-critic-agent", "swarm-synthesizer-agent")
# Weighted-consensus role weights: evidence/critique roles weigh more
# on factual proposals; coordinator/synthesizer are neutral 1.0.
AGENT_WEIGHTS = {"swarm-coordinator-agent": 1.0,
                 "swarm-researcher-agent": 1.2,
                 "swarm-critic-agent": 1.1,
                 "swarm-synthesizer-agent": 1.0}


class InputError(ValueError):
    """Bad user input; CLI maps this to exit 2 without a traceback."""


def reject_secret_shaped(text, where="input"):
    if text and isinstance(text, str) and SECRET_RE.search(text):
        raise InputError(
            f"secret-shaped value in {where} refused (not echoed); "
            "this agent never takes seeds, private keys, or credentials")
    if text and isinstance(text, str):
        words = text.strip().split()
        if len(words) in (12, 15, 18, 21, 24) and all(
                w.isalpha() and w.islower() for w in words):
            raise InputError(
                f"seed-phrase-shaped value in {where} refused "
                "(not echoed); never enter a seed phrase here")


def _req_str(name, value):
    reject_secret_shaped(value, name)
    if not isinstance(value, str) or not value.strip():
        raise InputError(f"{name} must be a non-empty string")
    return value.strip()


def _num(name, value, lo, hi):
    try:
        v = float(value)
    except (TypeError, ValueError):
        raise InputError(f"{name} must be a number")
    if not math.isfinite(v) or not lo <= v <= hi:
        raise InputError(f"{name} must be in [{lo}, {hi}]")
    return v


# ---------------------------------------------------------------- board

def board_id_for(problem):
    return "board-" + hashlib.sha256(
        problem.strip().lower().encode()).hexdigest()[:12]


TEMPLATES = [
    (("security", "vulnerab", "exploit", "breach", "threat"),
     ["Scope the system and authorized boundary",
      "Gather evidence of the weakness",
      "Assess risk and affected assets",
      "Critique proposed mitigations",
      "Synthesize mitigation plan"]),
    (("bug", "debug", "crash", "error", "broken", "fix", "fails",
      "failing"),
     ["Reproduce the failure",
      "Isolate the root cause with evidence",
      "Propose a fix",
      "Critique the fix for regressions",
      "Verify the fix and synthesize result"]),
    (("performance", "slow", "latency", "optimize", "speed"),
     ["Measure the baseline",
      "Profile and find the bottleneck",
      "Propose an optimization",
      "Critique trade-offs of the optimization",
      "Verify improvement and synthesize result"]),
    (("compare", "choose", "which", "research", "evaluate", "versus",
      " vs "),
     ["Define decision criteria",
      "Gather evidence on each option",
      "Compare options against criteria",
      "Critique assumptions and gaps",
      "Synthesize a recommendation"]),
    (("design", "build", "app", "feature", "create", "implement"),
     ["Clarify requirements and constraints",
      "Research options and prior art",
      "Design the solution",
      "Critique risks and edge cases",
      "Synthesize the implementation plan"]),
    (("data", "analysis", "analyze", "metric", "report"),
     ["Define the question and metrics",
      "Collect supplied data",
      "Analyze the data",
      "Critique assumptions and data quality",
      "Synthesize findings"]),
]
DEFAULT_TEMPLATE = ["Clarify the problem and success criteria",
                    "Gather evidence",
                    "Propose a solution",
                    "Critique the proposal",
                    "Synthesize the final answer"]


def owner_for(title):
    t = title.lower()
    if any(k in t for k in ("gather", "research", "evidence",
                            "collect", "measure", "profile",
                            "reproduce", "data", "compare options")):
        return "swarm-researcher-agent"
    if any(k in t for k in ("critique", "verify", "risk", "assess",
                            "edge case", "assumption")):
        return "swarm-critic-agent"
    if any(k in t for k in ("synthesize", "recommend", "final answer",
                            "plan", "findings", "result")):
        return "swarm-synthesizer-agent"
    return "swarm-coordinator-agent"


def decompose(problem, subtasks=None):
    """Deterministic decomposition: explicit subtasks win; otherwise a
    keyword template. Tasks chain-depend in order."""
    problem = _req_str("problem", problem)
    if subtasks:
        if isinstance(subtasks, str):
            titles = [s.strip() for s in subtasks.split(";") if s.strip()]
        else:
            titles = [str(s).strip() for s in subtasks if str(s).strip()]
        if not titles:
            raise InputError("subtasks must name at least one task")
        for t in titles:
            reject_secret_shaped(t, "subtask")
        template = "explicit"
    else:
        low = " " + problem.lower() + " "
        titles, template = DEFAULT_TEMPLATE, "default"
        for keys, cand in TEMPLATES:
            if any(k in low for k in keys):
                titles, template = cand, keys[0]
                break
    tasks = []
    for i, title in enumerate(titles, 1):
        tasks.append({
            "id": f"T{i}", "title": title, "owner": owner_for(title),
            "status": "todo",
            "depends_on": [f"T{i-1}"] if i > 1 else [],
            "evidence": [], "critiques": []})
    return {"template": template, "tasks": tasks}


def new_board(problem, subtasks=None, synthetic=False):
    problem = _req_str("problem", problem)
    dec = decompose(problem, subtasks)
    board = {"board_id": board_id_for(problem), "problem": problem,
             "synthetic": bool(synthetic), "tasks": dec["tasks"],
             "proposals": [], "blockers": [], "log": []}
    log(board, "swarm-coordinator-agent", "init",
        f"decomposed via {dec['template']} template into "
        f"{len(dec['tasks'])} tasks")
    return board


def log(board, agent, action, detail):
    board.setdefault("log", []).append(
        {"agent": agent, "action": action, "detail": detail})


def validate_board(board):
    if not isinstance(board, dict):
        raise InputError("board must be a JSON object")
    reject_secret_shaped(json.dumps(board), "board")
    if not isinstance(board.get("problem"), str) or \
            not board["problem"].strip():
        raise InputError("board.problem is missing/unavailable")
    board.setdefault("board_id", board_id_for(board["problem"]))
    board.setdefault("synthetic", False)
    for key in ("tasks", "proposals", "blockers", "log"):
        board.setdefault(key, [])
        if not isinstance(board[key], list):
            raise InputError(f"board.{key} must be a list")
    seen = set()
    for t in board["tasks"]:
        if not isinstance(t, dict) or not t.get("id") or \
                not t.get("title"):
            raise InputError("each task needs id and title")
        if t["id"] in seen:
            raise InputError(f"duplicate task id {t['id']}")
        seen.add(t["id"])
        t.setdefault("owner", "unassigned")
        t.setdefault("status", "todo")
        if t["status"] not in STATUSES:
            raise InputError(f"task {t['id']} status must be one of "
                             f"{STATUSES}")
        t.setdefault("depends_on", [])
        t.setdefault("evidence", [])
        t.setdefault("critiques", [])
        for e in t["evidence"]:
            if not isinstance(e, dict) or not e.get("claim"):
                raise InputError(f"task {t['id']} evidence needs a claim")
            e.setdefault("source", "unavailable")
            e["confidence"] = _num("evidence.confidence",
                                   e.get("confidence", 0), 0, 1)
        for c in t["critiques"]:
            if not isinstance(c, dict):
                raise InputError(f"task {t['id']} critique must be object")
            c.setdefault("by", "unavailable")
            c["score"] = _num("critique.score", c.get("score"), 0, 10)
            c.setdefault("note", "")
    for p in board["proposals"]:
        if not isinstance(p, dict) or not p.get("id") or \
                not p.get("text"):
            raise InputError("each proposal needs id and text")
        p.setdefault("by", "unavailable")
        p.setdefault("votes", {})
        if not isinstance(p["votes"], dict):
            raise InputError("proposal.votes must be an object")
        for a, s in p["votes"].items():
            p["votes"][a] = _num("vote score", s, 0, 10)
    return board


def find_task(board, task_id):
    for t in board["tasks"]:
        if t["id"] == task_id:
            return t
    raise InputError(f"task {task_id} not found on board "
                     f"(available: {[t['id'] for t in board['tasks']]})")


import json  # noqa: E402  (used by validate_board)


# ------------------------------------------------------------- graph

def detect_cycles(board):
    """Return list of dependency cycles (each a list of task ids)."""
    deps = {t["id"]: [d for d in t["depends_on"]
                      if any(x["id"] == d for x in board["tasks"])]
            for t in board["tasks"]}
    cycles, state, stack = [], {}, []

    def visit(node):
        state[node] = 1
        stack.append(node)
        for dep in deps.get(node, []):
            if state.get(dep) == 1:
                cycles.append(stack[stack.index(dep):] + [dep])
            elif state.get(dep, 0) == 0:
                visit(dep)
        stack.pop()
        state[node] = 2

    for tid in deps:
        if state.get(tid, 0) == 0:
            visit(tid)
    # Dedupe identical cycles.
    uniq, seen = [], set()
    for c in cycles:
        key = tuple(sorted(set(c)))
        if key not in seen:
            seen.add(key)
            uniq.append(c)
    return uniq


def ready_tasks(board):
    done = {t["id"] for t in board["tasks"] if t["status"] == "done"}
    ready, waiting = [], []
    for t in board["tasks"]:
        if t["status"] != "todo":
            continue
        unmet = [d for d in t["depends_on"] if d not in done]
        (waiting if unmet else ready).append(
            {"id": t["id"], "title": t["title"], "owner": t["owner"],
             **({"waiting_on": unmet} if unmet else {})})
    return {"ready": ready, "waiting": waiting,
            "cycles": detect_cycles(board)}


def assign_tasks(board, task_id=None, owner=None):
    if task_id:
        owner = _req_str("owner", owner)
        t = find_task(board, task_id)
        old, t["owner"] = t["owner"], owner
        log(board, "swarm-coordinator-agent", "assign",
            f"{task_id}: {old} -> {owner}")
        return {"assigned": [{"id": task_id, "owner": owner}]}
    assigned = []
    for t in board["tasks"]:
        if t["owner"] in ("unassigned", "", None):
            t["owner"] = owner_for(t["title"])
            assigned.append({"id": t["id"], "owner": t["owner"]})
    log(board, "swarm-coordinator-agent", "assign",
        f"auto-assigned {len(assigned)} tasks by role keywords")
    return {"assigned": assigned,
            "owners": {t["id"]: t["owner"] for t in board["tasks"]}}


def update_status(board, task_id, status, force=False):
    if status not in STATUSES:
        raise InputError(f"status must be one of {STATUSES}")
    t = find_task(board, task_id)
    if status == "done" and not force:
        done = {x["id"] for x in board["tasks"]
                if x["status"] == "done"}
        unmet = [d for d in t["depends_on"] if d not in done]
        if unmet:
            raise InputError(
                f"cannot mark {task_id} done: dependencies not done: "
                f"{unmet} (use --force to override, recorded in log)")
    old, t["status"] = t["status"], status
    log(board, "swarm-coordinator-agent", "update",
        f"{task_id}: {old} -> {status}" + (" (forced)" if force else ""))
    return {"id": task_id, "status": status, "previous": old}


def escalate(board):
    """Blocked tasks, dependency cycles, and tasks stuck behind a
    blocked/missing dependency. Writes board.blockers."""
    by_id = {t["id"]: t for t in board["tasks"]}
    dependents = {tid: 0 for tid in by_id}
    for t in board["tasks"]:
        for d in t["depends_on"]:
            if d in dependents:
                dependents[d] += 1
    found = []
    for cycle in detect_cycles(board):
        found.append({"task_id": cycle[0],
                      "reason": "dependency cycle: " +
                                " -> ".join(cycle),
                      "severity": "high"})
    for t in board["tasks"]:
        if t["status"] == "blocked":
            found.append({
                "task_id": t["id"], "reason": "task marked blocked",
                "severity": "high" if dependents[t["id"]] else "medium"})
        for d in t["depends_on"]:
            if d not in by_id:
                found.append({"task_id": t["id"],
                              "reason": f"depends on missing task {d}",
                              "severity": "high"})
            elif by_id[d]["status"] == "blocked" and \
                    t["status"] != "done":
                found.append({"task_id": t["id"],
                              "reason": f"waiting on blocked task {d}",
                              "severity": "medium"})
    # Preserve manually-recorded blockers not rediscovered here.
    keys = {(b["task_id"], b["reason"]) for b in found}
    for b in board.get("blockers", []):
        if (b.get("task_id"), b.get("reason")) not in keys:
            found.append(b)
    board["blockers"] = found
    log(board, "swarm-coordinator-agent", "escalate",
        f"{len(found)} blockers escalated")
    return {"blockers": found,
            "high": sum(1 for b in found if b["severity"] == "high"),
            "escalate_to": "Erik" if any(
                b["severity"] == "high" for b in found) else None}


def status_summary(board):
    counts = {s: sum(1 for t in board["tasks"] if t["status"] == s)
              for s in STATUSES}
    total = len(board["tasks"])
    return {"board_id": board["board_id"], "problem": board["problem"],
            "synthetic": board["synthetic"], "task_counts": counts,
            "total_tasks": total,
            "done_fraction": round(counts["done"] / total, 4)
            if total else None,
            "proposals": len(board["proposals"]),
            "blockers": len(board["blockers"]),
            "ready": [r["id"] for r in ready_tasks(board)["ready"]],
            "cycles": detect_cycles(board),
            "tasks": [{"id": t["id"], "title": t["title"],
                       "owner": t["owner"], "status": t["status"],
                       "depends_on": t["depends_on"],
                       "evidence_count": len(t["evidence"]),
                       "critique_count": len(t["critiques"])}
                      for t in board["tasks"]]}


# ------------------------------------------------------------- evidence

def source_quality(source):
    """Deterministic source-quality weight in [0,1] + label."""
    if not source or not isinstance(source, str) or \
            source.strip().lower() in ("unknown", "unavailable", "none",
                                       "n/a", ""):
        return 0.0, "unavailable"
    s = source.lower()
    if any(k in s for k in ("synthetic", "demo", "example")):
        return 0.25, "synthetic"
    if any(k in s for k in (".gov", ".edu", "peer-reviewed",
                            "peer reviewed", "journal", "rfc",
                            "standard", "official")):
        return 1.0, "authoritative"
    if any(k in s for k in ("docs", "documentation", "manual",
                            "specification", "spec ")):
        return 0.9, "documentation"
    if any(k in s for k in ("test", "measurement", "measured", "log",
                            "benchmark", "reproduc")):
        return 0.85, "measured"
    if any(k in s for k in ("wikipedia", "encyclopedia")):
        return 0.6, "reference"
    if any(k in s for k in ("blog", "medium", "substack", "opinion")):
        return 0.45, "blog/opinion"
    if any(k in s for k in ("forum", "reddit", "stackoverflow",
                            "social", "twitter", "x.com")):
        return 0.35, "forum/social"
    if s.startswith(("http://", "https://")):
        return 0.55, "web"
    if "supplied" in s or "internal" in s:
        return 0.7, "supplied"
    return 0.5, "unclassified"


def _norm(text):
    return re.sub(r"[^a-z0-9 ]", "", str(text).lower()).strip()


def add_evidence(board, task_id, claim, source, confidence):
    claim = _req_str("claim", claim)
    source = _req_str("source", source)
    conf = _num("confidence", confidence, 0, 1)
    t = find_task(board, task_id)
    for e in t["evidence"]:
        if _norm(e["claim"]) == _norm(claim) and \
                _norm(e["source"]) == _norm(source):
            return {"task_id": task_id, "added": False,
                    "deduped": True,
                    "note": "identical claim+source already on board",
                    "evidence_count": len(t["evidence"])}
    q, label = source_quality(source)
    t["evidence"].append({"claim": claim, "source": source,
                          "confidence": conf})
    log(board, "swarm-researcher-agent", "evidence",
        f"{task_id}: claim added (source quality {label} {q})")
    return {"task_id": task_id, "added": True, "deduped": False,
            "source_quality": q, "source_label": label,
            "evidence_count": len(t["evidence"])}


def evidence_score(task):
    ev = task["evidence"]
    if not ev:
        return {"task_id": task["id"], "score": None,
                "label": "unavailable — no evidence supplied",
                "evidence_count": 0}
    weighted, qsum, sources = 0.0, 0.0, set()
    for e in ev:
        q, _ = source_quality(e["source"])
        weighted += e["confidence"] * q
        qsum += q
        sources.add(_norm(e["source"]))
    wconf = weighted / qsum if qsum else 0.0
    coverage = min(1.0, len(ev) / 3)
    diversity = len(sources) / len(ev)
    score = round(10 * (0.6 * wconf + 0.25 * coverage +
                        0.15 * diversity), 3)
    return {"task_id": task["id"], "score": score,
            "weighted_confidence": round(wconf, 4),
            "coverage": round(coverage, 4),
            "source_diversity": round(diversity, 4),
            "evidence_count": len(ev),
            "sources": [{"source": e["source"],
                         "quality": source_quality(e["source"])[0],
                         "label": source_quality(e["source"])[1]}
                        for e in ev]}


def gaps(board):
    out = []
    for t in board["tasks"]:
        if not t["evidence"]:
            out.append({"task_id": t["id"], "title": t["title"],
                        "status": t["status"], "gap": "no evidence"})
        else:
            sc = evidence_score(t)
            if sc["score"] is not None and sc["score"] < 4:
                out.append({"task_id": t["id"], "title": t["title"],
                            "status": t["status"],
                            "gap": "weak evidence",
                            "score": sc["score"]})
    return {"gaps": out, "gap_count": len(out),
            "tasks_with_evidence": sum(
                1 for t in board["tasks"] if t["evidence"])}


# ------------------------------------------------------------- critique

def rubric_score(evidence=None, logic=None, risk=None):
    """Weighted rubric: evidence 40%, logic 35%, risk 25% (0-10 each).
    Missing sub-scores are unavailable, never assumed."""
    parts = [("evidence", evidence, 0.40), ("logic", logic, 0.35),
             ("risk", risk, 0.25)]
    given = [(n, _num(n, v, 0, 10), w) for n, v, w in parts
             if v is not None]
    if not given:
        raise InputError("rubric needs at least one sub-score")
    wsum = sum(w for _, _, w in given)
    score = round(sum(v * w for _, v, w in given) / wsum, 3)
    return {"score": score,
            "subscores": {n: v for n, v, _ in given},
            "missing": [n for n, v, _ in parts if v is None]}


def add_critique(board, task_id, score, note, by="swarm-critic-agent"):
    score = _num("score", score, 0, 10)
    note = _req_str("note", note)
    by = _req_str("by", by)
    t = find_task(board, task_id)
    t["critiques"].append({"by": by, "score": score, "note": note})
    log(board, by, "critique", f"{task_id}: score {score}")
    scores = [c["score"] for c in t["critiques"]]
    return {"task_id": task_id, "score": score,
            "critique_count": len(scores),
            "mean_score": round(sum(scores) / len(scores), 3)}


def verify(board):
    by_id = {t["id"]: t for t in board["tasks"]}
    unsupported, violations, warnings = [], [], []
    for t in board["tasks"]:
        for e in t["evidence"]:
            q, label = source_quality(e["source"])
            if q <= 0.35 or e["confidence"] < 0.3:
                unsupported.append({
                    "task_id": t["id"], "claim": e["claim"],
                    "source": e["source"], "confidence": e["confidence"],
                    "source_quality": q, "source_label": label,
                    "reason": "low source quality or low confidence"})
        if t["status"] == "done":
            unmet = [d for d in t["depends_on"]
                     if d not in by_id or by_id[d]["status"] != "done"]
            if unmet:
                violations.append({
                    "task_id": t["id"], "kind": "done_without_deps",
                    "unmet_dependencies": unmet})
            if not t["evidence"]:
                violations.append({"task_id": t["id"],
                                   "kind": "done_without_evidence"})
            low = [c for c in t["critiques"] if c["score"] < 4]
            if low:
                warnings.append({"task_id": t["id"],
                                 "kind": "done_despite_low_critique",
                                 "scores": [c["score"] for c in low]})
        for d in t["depends_on"]:
            if d not in by_id:
                violations.append({"task_id": t["id"],
                                   "kind": "missing_dependency",
                                   "dependency": d})
    cycles = detect_cycles(board)
    verdict = "fail" if (violations or cycles) else (
        "warn" if (unsupported or warnings) else "pass")
    return {"verdict": verdict, "unsupported_claims": unsupported,
            "violations": violations, "warnings": warnings,
            "cycles": cycles}


# ------------------------------------------------------------- proposals

def add_proposal(board, text, by):
    text = _req_str("text", text)
    by = _req_str("by", by)
    pid = f"P{len(board['proposals']) + 1}"
    while any(p["id"] == pid for p in board["proposals"]):
        pid = "P" + str(int(pid[1:]) + 1)
    board["proposals"].append({"id": pid, "by": by, "text": text,
                               "votes": {}})
    log(board, by, "propose", f"{pid} proposed")
    return {"proposal_id": pid, "by": by, "text": text}


def add_vote(board, proposal_id, agent, score):
    agent = _req_str("agent", agent)
    score = _num("score", score, 0, 10)
    for p in board["proposals"]:
        if p["id"] == proposal_id:
            p["votes"][agent] = score
            log(board, agent, "vote", f"{proposal_id}: {score}")
            return {"proposal_id": proposal_id, "agent": agent,
                    "score": score, "vote_count": len(p["votes"])}
    raise InputError(f"proposal {proposal_id} not found on board")


def proposal_scores(board):
    rows = []
    for p in board["proposals"]:
        votes = p["votes"]
        if not votes:
            rows.append({"id": p["id"], "by": p["by"], "text": p["text"],
                         "weighted_score": None,
                         "label": "unavailable — no votes",
                         "vote_count": 0})
            continue
        wsum = sum(AGENT_WEIGHTS.get(a, 1.0) for a in votes)
        wmean = sum(s * AGENT_WEIGHTS.get(a, 1.0)
                    for a, s in votes.items()) / wsum
        mean = sum(votes.values()) / len(votes)
        var = sum((s - mean) ** 2 for s in votes.values()) / len(votes)
        rows.append({"id": p["id"], "by": p["by"], "text": p["text"],
                     "weighted_score": round(wmean, 3),
                     "mean_score": round(mean, 3),
                     "spread_stddev": round(math.sqrt(var), 3),
                     "agreement": round(max(0.0, 1 - math.sqrt(var) / 5),
                                        3),
                     "supporters": sum(1 for s in votes.values()
                                       if s >= 6),
                     "vote_count": len(votes), "votes": dict(votes)})
    rows.sort(key=lambda r: (r["weighted_score"] is None,
                             -(r["weighted_score"] or 0), r["id"]))
    return rows


def debate(board):
    rows = proposal_scores(board)
    if not rows:
        return {"proposals": [], "winner": None,
                "label": "unavailable — no proposals on board"}
    return {"proposals": rows,
            "winner": rows[0]["id"]
            if rows[0]["weighted_score"] is not None else None,
            "weights": AGENT_WEIGHTS}


def consensus(board):
    rows = [r for r in proposal_scores(board)
            if r["weighted_score"] is not None]
    if not rows:
        return {"consensus": False, "winner": None,
                "label": "unavailable — no voted proposals",
                "proposals": proposal_scores(board)}
    top = rows[0]
    margin = round(top["weighted_score"] - rows[1]["weighted_score"], 3) \
        if len(rows) > 1 else None
    reached = top["weighted_score"] >= 6 and top["agreement"] >= 0.6 \
        and (margin is None or margin >= 0.5)
    return {"consensus": reached, "winner": top["id"],
            "winner_text": top["text"],
            "weighted_score": top["weighted_score"],
            "agreement": top["agreement"], "margin_over_next": margin,
            "rule": "weighted>=6, agreement>=0.6, margin>=0.5",
            "proposals": rows, "weights": AGENT_WEIGHTS}


# ------------------------------------------------------------- synthesis

def blockers_summary(board):
    by_id = {t["id"]: t for t in board["tasks"]}
    unresolved = [b for b in board["blockers"]
                  if by_id.get(b.get("task_id"), {}).get("status")
                  != "done"]
    return {"blockers": board["blockers"], "unresolved": unresolved,
            "unresolved_count": len(unresolved),
            "blocked_tasks": [t["id"] for t in board["tasks"]
                              if t["status"] == "blocked"]}


def synthesize(board):
    done = [t for t in board["tasks"] if t["status"] == "done"]
    total = len(board["tasks"])
    done_ratio = len(done) / total if total else 0.0
    ev_scores = [evidence_score(t)["score"] for t in done
                 if evidence_score(t)["score"] is not None]
    ev_norm = (sum(ev_scores) / len(ev_scores) / 10) if ev_scores else 0.0
    crit = [c["score"] for t in done for c in t["critiques"]]
    crit_norm = (sum(crit) / len(crit) / 10) if crit else None
    blk = blockers_summary(board)
    penalty = min(0.2, 0.05 * blk["unresolved_count"])
    confidence = 0.4 * done_ratio + 0.4 * ev_norm + \
        0.2 * (crit_norm if crit_norm is not None else 0.0) - penalty
    confidence = round(max(0.0, min(1.0, confidence)), 3)
    cons = consensus(board)
    if not done:
        answer = None
    else:
        lines = [f"Problem: {board['problem']}"]
        for t in done:
            claims = "; ".join(
                f"{e['claim']} (source: {e['source']}, "
                f"confidence {e['confidence']})"
                for e in t["evidence"]) or \
                "no evidence supplied — claim unavailable"
            lines.append(f"- {t['id']} {t['title']}: {claims}")
        if cons["winner"]:
            lines.append(
                f"Leading proposal {cons['winner']} "
                f"(weighted {cons['weighted_score']}/10, "
                f"consensus={cons['consensus']}): {cons['winner_text']}")
        answer = "\n".join(lines)
    return {"board_id": board["board_id"], "problem": board["problem"],
            "synthetic": board["synthetic"],
            "final_answer": answer,
            "final_answer_label": "assembled only from done tasks and "
            "their supplied evidence" if answer else
            "unavailable — no done tasks; nothing invented",
            "confidence": confidence,
            "confidence_inputs": {
                "done_ratio": round(done_ratio, 4),
                "evidence_norm": round(ev_norm, 4),
                "critique_norm": round(crit_norm, 4)
                if crit_norm is not None else "unavailable",
                "blocker_penalty": penalty},
            "done_tasks": [t["id"] for t in done],
            "open_tasks": [t["id"] for t in board["tasks"]
                           if t["status"] != "done"],
            "unresolved_blockers": blk["unresolved"],
            "consensus": {"reached": cons["consensus"],
                          "winner": cons["winner"]},
            "verification": verify(board)["verdict"]}


def synthetic_board():
    """Labeled synthetic demo board, built through the real logic."""
    b = new_board("Synthetic demo: choose a caching approach for a "
                  "slow dashboard", synthetic=True)
    add_evidence(b, "T1", "Synthetic baseline latency is 900ms",
                 "synthetic measurement log", 0.8)
    add_evidence(b, "T2", "Synthetic cache hit rate would be 70%",
                 "synthetic benchmark", 0.7)
    update_status(b, "T1", "done")
    add_critique(b, "T1", 8, "Synthetic critique: baseline is clear")
    add_proposal(b, "Synthetic proposal: add a read-through cache",
                 "swarm-researcher-agent")
    add_proposal(b, "Synthetic proposal: rewrite the dashboard",
                 "swarm-coordinator-agent")
    add_vote(b, "P1", "swarm-researcher-agent", 9)
    add_vote(b, "P1", "swarm-critic-agent", 8)
    add_vote(b, "P1", "swarm-synthesizer-agent", 8)
    add_vote(b, "P2", "swarm-researcher-agent", 4)
    add_vote(b, "P2", "swarm-critic-agent", 3)
    return b
