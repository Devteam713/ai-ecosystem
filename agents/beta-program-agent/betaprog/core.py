"""Beta program core: masked tester roster, cohort/invite waves, feedback
triage with supplied sentiment tags, bug severity scoring, beta exit
criteria. Pure functions over plain dicts.

Invariants: tester PII is masked in every view/report (name -> initials,
email -> first char + domain); sentiment is only what was supplied, never
inferred (missing = untagged/unavailable); invites are never sent by this
tool (invites_sent_by_agent always False); beta exit is a human decision
(beta_exit_executed always False).
"""
from __future__ import annotations

import json
import re
from pathlib import Path

TESTER_STATUSES = ("invited", "active", "inactive", "completed", "withdrawn")
WAVE_STATUSES = ("planned", "open", "closed")
CATEGORIES = ("bug", "feature", "usability", "praise", "other")
SENTIMENTS = ("positive", "neutral", "negative")
FEEDBACK_STATUSES = ("new", "triaged", "in_progress", "resolved",
                     "wont_fix", "duplicate")
COMPARATORS = (">=", "<=", "==")
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


class BetaError(ValueError):
    pass


def empty_store() -> dict:
    return {"label": None, "testers": [], "waves": [], "feedback": [],
            "exit_criteria": []}


def load_store(path) -> dict:
    p = Path(path)
    if not p.exists():
        raise BetaError(f"store not found: {path} (create one with `add`, "
                        "or run `demo` for the synthetic sample)")
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
    except json.JSONDecodeError as e:
        raise BetaError(f"invalid JSON in {path}: {e}") from e
    if not isinstance(data, dict):
        raise BetaError("store must be a JSON object")
    store = empty_store()
    store.update({k: data.get(k, v) for k, v in store.items()})
    for key in ("testers", "waves", "feedback", "exit_criteria"):
        if not isinstance(store[key], list):
            raise BetaError(f"{key} must be a list")
    return store


def save_store(path, store: dict) -> None:
    Path(path).write_text(json.dumps(store, indent=2) + "\n", encoding="utf-8")


def _next_id(items, prefix):
    nums = [int(m.group(1)) for it in items
            if (m := re.match(rf"^{prefix}-(\d+)$", str(it.get("id", ""))))]
    return f"{prefix}-{(max(nums) + 1) if nums else 1}"


def _require(value, name):
    if value is None or (isinstance(value, str) and not value.strip()):
        raise BetaError(f"{name} is required")
    return value


def _add(store, key, item):
    if any(i["id"] == item["id"] for i in store[key]):
        raise BetaError(f"duplicate id {item['id']}")
    store[key].append(item)
    return item


def mask_email(email):
    if not email or "@" not in str(email):
        return "unavailable"
    local, domain = str(email).split("@", 1)
    return f"{local[:1]}***@{domain}"


def mask_name(name):
    if not name:
        return "unavailable"
    return " ".join(f"{part[:1]}." for part in str(name).split())


def tester_view(tester: dict) -> dict:
    """PII-masked view — the only tester shape reports/CLI list emit."""
    return {"id": tester["id"], "name_masked": mask_name(tester.get("name")),
            "email_masked": mask_email(tester.get("email")),
            "status": tester.get("status"), "wave_id": tester.get("wave_id"),
            "segment": tester.get("segment"),
            "joined": tester.get("joined")}


def add_wave(store, name, capacity=None, status="planned", item_id=None):
    _require(name, "name")
    if status not in WAVE_STATUSES:
        raise BetaError(f"status must be one of {WAVE_STATUSES}")
    if capacity is not None and int(capacity) <= 0:
        raise BetaError("capacity must be > 0")
    return _add(store, "waves",
                {"id": item_id or _next_id(store["waves"], "WAVE"),
                 "name": name, "capacity": capacity, "status": status})


def add_tester(store, name=None, email=None, status="invited", wave_id=None,
               segment=None, joined=None, item_id=None):
    if not name and not email:
        raise BetaError("tester needs a name and/or email (stored locally, "
                        "masked in every output)")
    if status not in TESTER_STATUSES:
        raise BetaError(f"status must be one of {TESTER_STATUSES}")
    if joined is not None and not DATE_RE.match(str(joined)):
        raise BetaError("joined must look like YYYY-MM-DD")
    if wave_id:
        wave = next((w for w in store["waves"] if w["id"] == wave_id), None)
        if wave is None:
            raise BetaError(f"wave_id {wave_id} not in store")
        if wave.get("capacity") is not None:
            assigned = sum(1 for t in store["testers"]
                           if t.get("wave_id") == wave_id
                           and t.get("status") != "withdrawn")
            if assigned >= int(wave["capacity"]):
                raise BetaError(
                    f"wave {wave_id} is at capacity "
                    f"({assigned}/{wave['capacity']}); raise capacity or "
                    "use another wave — invites are not sent by this tool")
    tester = {"id": item_id or _next_id(store["testers"], "T"),
              "name": name, "email": email, "status": status,
              "wave_id": wave_id, "segment": segment, "joined": joined,
              "invites_sent_by_agent": False}
    _add(store, "testers", tester)
    return tester_view(tester)


def wave_summary(store) -> list:
    out = []
    for w in store["waves"]:
        assigned = [t for t in store["testers"]
                    if t.get("wave_id") == w["id"]
                    and t.get("status") != "withdrawn"]
        cap = w.get("capacity")
        out.append({**w, "assigned": len(assigned),
                    "active": sum(1 for t in assigned
                                  if t.get("status") == "active"),
                    "fill_pct": (round(len(assigned) / cap * 100, 2)
                                 if cap else None),
                    "available": bool(cap),
                    "reason": None if cap else
                    "capacity not recorded — fill unavailable"})
    return out


def roster_summary(store) -> dict:
    by_status = {s: 0 for s in TESTER_STATUSES}
    for t in store["testers"]:
        by_status[t.get("status", "invited")] = \
            by_status.get(t.get("status", "invited"), 0) + 1
    return {"testers": len(store["testers"]), "by_status": by_status,
            "roster_masked": [tester_view(t) for t in store["testers"]],
            "waves": wave_summary(store),
            "invites_sent_by_agent": False}


def severity_score(feedback: dict) -> dict:
    """Bug severity = impact (1-5) x frequency (1-5). Bands: >=20
    critical, >=12 high, >=6 medium, else low. Missing input ->
    unavailable, never defaulted."""
    impact, freq = feedback.get("impact"), feedback.get("frequency")
    if impact is None or freq is None:
        return {"value": None, "band": None, "available": False,
                "reason": "impact and/or frequency not supplied — "
                          "severity unavailable"}
    value = float(impact) * float(freq)
    band = ("critical" if value >= 20 else "high" if value >= 12 else
            "medium" if value >= 6 else "low")
    return {"value": value, "band": band, "available": True, "reason": None}


def add_feedback(store, title, category="other", sentiment=None,
                 status="new", tester_id=None, impact=None, frequency=None,
                 item_id=None):
    _require(title, "title")
    if category not in CATEGORIES:
        raise BetaError(f"category must be one of {CATEGORIES}")
    if sentiment is not None and sentiment not in SENTIMENTS:
        raise BetaError(f"sentiment must be one of {SENTIMENTS} or omitted "
                        "(sentiment is supplied, never inferred)")
    if status not in FEEDBACK_STATUSES:
        raise BetaError(f"status must be one of {FEEDBACK_STATUSES}")
    for name, v in (("impact", impact), ("frequency", frequency)):
        if v is not None and not (1 <= float(v) <= 5):
            raise BetaError(f"{name} must be 1..5")
    if tester_id and not any(t["id"] == tester_id for t in store["testers"]):
        raise BetaError(f"tester_id {tester_id} not in store")
    return _add(store, "feedback",
                {"id": item_id or _next_id(store["feedback"], "FB"),
                 "title": title, "category": category,
                 "sentiment": sentiment, "status": status,
                 "tester_id": tester_id, "impact": impact,
                 "frequency": frequency})


def feedback_view(fb: dict) -> dict:
    out = dict(fb)
    out["sentiment_tag"] = fb.get("sentiment") or "untagged"
    out["severity"] = severity_score(fb)
    return out


def triage(store) -> dict:
    views = [feedback_view(f) for f in store["feedback"]]
    bugs = [v for v in views if v["category"] == "bug"]
    scored = [v["severity"]["value"] for v in bugs if v["severity"]["available"]]
    return {
        "feedback": len(views),
        "by_category": {c: sum(1 for v in views if v["category"] == c)
                        for c in CATEGORIES},
        "by_status": {s: sum(1 for v in views if v["status"] == s)
                      for s in FEEDBACK_STATUSES},
        "by_sentiment_supplied": {
            **{s: sum(1 for v in views if v.get("sentiment") == s)
               for s in SENTIMENTS},
            "untagged": sum(1 for v in views if not v.get("sentiment"))},
        "bugs": len(bugs),
        "bugs_by_severity_band": {
            b: sum(1 for v in bugs if v["severity"]["band"] == b)
            for b in ("critical", "high", "medium", "low")},
        "bugs_unscored": sum(1 for v in bugs
                             if not v["severity"]["available"]),
        "mean_bug_severity": (round(sum(scored) / len(scored), 2)
                              if scored else None),
        "mean_bug_severity_available": bool(scored),
        "open_critical_high_bugs": [
            v["id"] for v in bugs
            if v["severity"]["band"] in ("critical", "high")
            and v["status"] not in ("resolved", "wont_fix", "duplicate")],
        "items": views,
        "note": "sentiment counts use supplied tags only; untagged items "
                "are not inferred"}


def add_exit_criterion(store, name, target, current=None, comparator=">=",
                       unit=None, item_id=None):
    _require(name, "name")
    if target is None:
        raise BetaError("target is required")
    if comparator not in COMPARATORS:
        raise BetaError(f"comparator must be one of {COMPARATORS}")
    return _add(store, "exit_criteria",
                {"id": item_id or _next_id(store["exit_criteria"], "EXIT"),
                 "name": name, "target": target, "current": current,
                 "comparator": comparator, "unit": unit})


def criterion_view(c: dict) -> dict:
    out = dict(c)
    if c.get("current") is None:
        out.update(status="unavailable", available=False,
                   reason="current value not recorded — cannot evaluate")
        return out
    cur, tgt = float(c["current"]), float(c["target"])
    met = {">=": cur >= tgt, "<=": cur <= tgt, "==": cur == tgt}[c["comparator"]]
    out.update(status="met" if met else "unmet", available=True, reason=None)
    return out


def exit_readiness(store) -> dict:
    views = [criterion_view(c) for c in store["exit_criteria"]]
    met = sum(1 for v in views if v["status"] == "met")
    ready = bool(views) and met == len(views)
    return {"criteria": views, "total": len(views), "met": met,
            "unmet": [v["id"] for v in views if v["status"] == "unmet"],
            "unavailable": [v["id"] for v in views
                            if v["status"] == "unavailable"],
            "ready_for_human_decision": ready,
            "beta_exit_executed": False,
            "note": "readiness only; exiting beta is a named human's "
                    "decision outside this tool"
            if views else
            "no exit criteria recorded — readiness unavailable"}
