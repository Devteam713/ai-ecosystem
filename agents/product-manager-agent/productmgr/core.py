"""Product management core: roadmap/RICE, stories, release notes,
metrics tree, experiments. Pure functions over plain dicts.

Invariant: missing input -> {"available": False, "value": None, "reason": ...}
or an explicit "unavailable" string. Nothing is invented.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

ROADMAP_STATUSES = ("planned", "in_progress", "shipped", "deferred", "cancelled")
ITEM_TYPES = ("feature", "fix", "improvement", "chore")
STORY_STATUSES = ("backlog", "ready", "in_progress", "done")
DECISIONS = ("ship", "kill", "iterate", "pending")
QUARTER_RE = re.compile(r"^\d{4}-Q[1-4]$")


class ProductError(ValueError):
    pass


def empty_store() -> dict:
    return {"label": None, "roadmap": [], "stories": [],
            "metrics": {"north_star": None, "inputs": []},
            "experiments": []}


def load_store(path) -> dict:
    p = Path(path)
    if not p.exists():
        raise ProductError(f"store not found: {path} (create one with `add`, "
                           "or run `demo` for the synthetic sample)")
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
    except json.JSONDecodeError as e:
        raise ProductError(f"invalid JSON in {path}: {e}") from e
    if not isinstance(data, dict):
        raise ProductError("store must be a JSON object")
    store = empty_store()
    store.update({k: data.get(k, v) for k, v in store.items()})
    if not isinstance(store["metrics"], dict):
        raise ProductError("metrics must be an object")
    store["metrics"].setdefault("north_star", None)
    store["metrics"].setdefault("inputs", [])
    for key in ("roadmap", "stories", "experiments"):
        if not isinstance(store[key], list):
            raise ProductError(f"{key} must be a list")
    return store


def save_store(path, store: dict) -> None:
    Path(path).write_text(json.dumps(store, indent=2) + "\n", encoding="utf-8")


def _next_id(items, prefix):
    nums = []
    for it in items:
        m = re.match(rf"^{prefix}-(\d+)$", str(it.get("id", "")))
        if m:
            nums.append(int(m.group(1)))
    return f"{prefix}-{(max(nums) + 1) if nums else 1}"


def _require(value, name):
    if value is None or (isinstance(value, str) and not value.strip()):
        raise ProductError(f"{name} is required")
    return value


def add_roadmap_item(store, title, quarter, status="planned", item_type="feature",
                     reach=None, impact=None, confidence=None, effort=None,
                     owner=None, description=None, item_id=None) -> dict:
    _require(title, "title"); _require(quarter, "quarter")
    if not QUARTER_RE.match(quarter):
        raise ProductError(f"quarter must look like 2027-Q1, got {quarter!r}")
    if status not in ROADMAP_STATUSES:
        raise ProductError(f"status must be one of {ROADMAP_STATUSES}")
    if item_type not in ITEM_TYPES:
        raise ProductError(f"type must be one of {ITEM_TYPES}")
    if confidence is not None and not (0 < float(confidence) <= 1):
        raise ProductError("confidence must be in (0, 1] (e.g. 0.8 = 80%)")
    if effort is not None and float(effort) <= 0:
        raise ProductError("effort must be > 0 (person-weeks by convention)")
    if reach is not None and float(reach) < 0:
        raise ProductError("reach must be >= 0")
    if impact is not None and float(impact) < 0:
        raise ProductError("impact must be >= 0 (convention: 3=massive,2=high,1=medium,0.5=low,0.25=minimal)")
    item = {"id": item_id or _next_id(store["roadmap"], "RM"), "title": title,
            "quarter": quarter, "status": status, "type": item_type,
            "reach": reach, "impact": impact, "confidence": confidence,
            "effort": effort, "owner": owner, "description": description}
    if any(i["id"] == item["id"] for i in store["roadmap"]):
        raise ProductError(f"duplicate roadmap id {item['id']}")
    store["roadmap"].append(item)
    return item


def rice_score(item: dict) -> dict:
    """RICE = reach * impact * confidence / effort. Missing -> unavailable."""
    missing = [f for f in ("reach", "impact", "confidence", "effort")
               if item.get(f) is None]
    if missing:
        return {"id": item.get("id"), "title": item.get("title"),
                "value": None, "available": False,
                "reason": f"missing RICE input(s): {', '.join(missing)}"}
    if float(item["effort"]) <= 0:
        return {"id": item.get("id"), "title": item.get("title"),
                "value": None, "available": False, "reason": "effort must be > 0"}
    value = (float(item["reach"]) * float(item["impact"])
             * float(item["confidence"]) / float(item["effort"]))
    return {"id": item.get("id"), "title": item.get("title"),
            "quarter": item.get("quarter"), "status": item.get("status"),
            "reach": item["reach"], "impact": item["impact"],
            "confidence": item["confidence"], "effort": item["effort"],
            "value": round(value, 2), "available": True, "reason": None}


def rank_roadmap(store, status=None, quarter=None) -> dict:
    items = [i for i in store["roadmap"]
             if (status is None or i.get("status") == status)
             and (quarter is None or i.get("quarter") == quarter)]
    scored = [rice_score(i) for i in items]
    ranked = sorted([s for s in scored if s["available"]],
                    key=lambda s: s["value"], reverse=True)
    for n, s in enumerate(ranked, 1):
        s["rank"] = n
    return {"method": "RICE = reach * impact * confidence / effort",
            "ranked": ranked,
            "unscored": [s for s in scored if not s["available"]]}


def add_story(store, persona, need, benefit, acceptance_criteria=None,
              points=None, status="backlog", title=None, roadmap_id=None,
              item_type="feature", story_id=None) -> dict:
    _require(persona, "persona (As a ...)"); _require(need, "need (I want ...)")
    _require(benefit, "benefit (So that ...)")
    if status not in STORY_STATUSES:
        raise ProductError(f"story status must be one of {STORY_STATUSES}")
    if item_type not in ITEM_TYPES:
        raise ProductError(f"type must be one of {ITEM_TYPES}")
    if points is not None and float(points) < 0:
        raise ProductError("points must be >= 0")
    if roadmap_id and not any(i["id"] == roadmap_id for i in store["roadmap"]):
        raise ProductError(f"roadmap_id {roadmap_id} not in store")
    story = {"id": story_id or _next_id(store["stories"], "US"),
             "title": title or need, "persona": persona, "need": need,
             "benefit": benefit,
             "acceptance_criteria": list(acceptance_criteria or []),
             "points": points, "status": status, "roadmap_id": roadmap_id,
             "type": item_type}
    if any(s["id"] == story["id"] for s in store["stories"]):
        raise ProductError(f"duplicate story id {story['id']}")
    store["stories"].append(story)
    return story


def story_text(story: dict) -> str:
    return (f"As a {story['persona']}, I want {story['need']}, "
            f"so that {story['benefit']}.")


def backlog_summary(store) -> dict:
    by_status = {s: 0 for s in STORY_STATUSES}
    points = {s: 0.0 for s in STORY_STATUSES}
    unestimated = 0
    for st in store["stories"]:
        by_status[st.get("status", "backlog")] = \
            by_status.get(st.get("status", "backlog"), 0) + 1
        if st.get("points") is None:
            unestimated += 1
        else:
            points[st["status"]] += float(st["points"])
    return {"stories": len(store["stories"]), "by_status": by_status,
            "points_by_status": points, "unestimated_stories": unestimated,
            "note": "unestimated stories contribute 0 points; totals are a floor, not a forecast"}


def release_notes(store, version=None, date=None) -> dict:
    """Completed work grouped by type: shipped roadmap items + done stories."""
    groups = {t: [] for t in ITEM_TYPES}
    for i in store["roadmap"]:
        if i.get("status") == "shipped":
            groups.get(i.get("type", "feature"), groups["feature"]).append(
                {"id": i["id"], "title": i["title"], "source": "roadmap",
                 "description": i.get("description")})
    for s in store["stories"]:
        if s.get("status") == "done":
            groups.get(s.get("type", "feature"), groups["feature"]).append(
                {"id": s["id"], "title": s.get("title") or s["need"],
                 "source": "story", "description": story_text(s)})
    groups = {k: v for k, v in groups.items() if v}
    total = sum(len(v) for v in groups.values())
    lines = [f"# Release notes{(' ' + version) if version else ''}"
             f"{(' — ' + date) if date else ''}", ""]
    if not total:
        lines.append("No shipped roadmap items or done stories in the store — "
                     "nothing to announce (unavailable, not invented).")
    headings = {"feature": "New features", "fix": "Fixes",
                "improvement": "Improvements", "chore": "Chores"}
    for t in ITEM_TYPES:
        if t in groups:
            lines += [f"## {headings[t]}", ""]
            lines += [f"- {e['title']} ({e['id']})" for e in groups[t]] + [""]
    return {"version": version, "date": date, "completed_items": total,
            "groups": groups, "markdown": "\n".join(lines).rstrip() + "\n"}


def set_metric(store, name, current=None, target=None, unit=None,
               north_star=False) -> dict:
    _require(name, "metric name")
    m = {"name": name, "current": current, "target": target, "unit": unit}
    if north_star:
        store["metrics"]["north_star"] = m
    else:
        store["metrics"]["inputs"] = [
            x for x in store["metrics"]["inputs"] if x["name"] != name] + [m]
    return m


def _metric_progress(m):
    if not m:
        return {"available": False, "value": None,
                "reason": "metric not set in store"}
    out = dict(m)
    if m.get("current") is None or m.get("target") is None:
        out.update(progress_pct=None, gap=None, available=False,
                   reason="current and/or target missing — progress unavailable")
    elif float(m["target"]) == 0:
        out.update(progress_pct=None, gap=float(m["current"]), available=False,
                   reason="target is 0 — percent progress undefined")
    else:
        out.update(progress_pct=round(float(m["current"]) / float(m["target"]) * 100, 2),
                   gap=round(float(m["target"]) - float(m["current"]), 4),
                   available=True, reason=None)
    return out


def metrics_tree(store) -> dict:
    return {"north_star": _metric_progress(store["metrics"].get("north_star")),
            "input_metrics": [_metric_progress(m)
                              for m in store["metrics"].get("inputs", [])],
            "note": "progress = current/target; direction (higher/lower is better) is the owner's call, not assumed"}


def add_experiment(store, name, hypothesis, metric, baseline=None, result=None,
                   decision="pending", experiment_id=None) -> dict:
    _require(name, "name"); _require(hypothesis, "hypothesis")
    _require(metric, "metric")
    if decision not in DECISIONS:
        raise ProductError(f"decision must be one of {DECISIONS}")
    exp = {"id": experiment_id or _next_id(store["experiments"], "EXP"),
           "name": name, "hypothesis": hypothesis, "metric": metric,
           "baseline": baseline, "result": result, "decision": decision}
    if any(e["id"] == exp["id"] for e in store["experiments"]):
        raise ProductError(f"duplicate experiment id {exp['id']}")
    store["experiments"].append(exp)
    return exp


def experiment_view(exp: dict) -> dict:
    out = dict(exp)
    if exp.get("baseline") is None or exp.get("result") is None:
        out.update(lift_pct=None, available=False,
                   reason="baseline and/or result missing — lift unavailable")
    elif float(exp["baseline"]) == 0:
        out.update(lift_pct=None, available=False,
                   reason="baseline is 0 — percent lift undefined")
    else:
        out.update(lift_pct=round((float(exp["result"]) - float(exp["baseline"]))
                                  / abs(float(exp["baseline"])) * 100, 2),
                   available=True, reason=None)
    return out


def roadmap_summary(store) -> dict:
    by_status = {s: 0 for s in ROADMAP_STATUSES}
    by_quarter = {}
    for i in store["roadmap"]:
        by_status[i.get("status", "planned")] = \
            by_status.get(i.get("status", "planned"), 0) + 1
        by_quarter.setdefault(i.get("quarter", "unavailable"), []).append(i["id"])
    return {"items": len(store["roadmap"]), "by_status": by_status,
            "by_quarter": {q: by_quarter[q] for q in sorted(by_quarter)}}
