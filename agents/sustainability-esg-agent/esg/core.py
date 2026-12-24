"""Sustainability/ESG core: emissions inventory from user-supplied
activity x user-supplied factor, energy/water/waste tracking, goals
progress, disclosure checklist. Stdlib only, no network.

There are NO built-in emission factors and no framework-compliance
claims. Every factor must arrive in the input with a citation
(`factor_source`); a record without one is excluded and named, never
filled from memory. All emission figures are estimates.
"""
from __future__ import annotations

import json
from collections import Counter, defaultdict
from pathlib import Path

SECRET_KEYS = {"password", "secret", "token", "api_key", "private_key",
               "seed"}
# Generic disclosure topics only - a checklist structure, NOT a claim of
# compliance with any named framework (GRI/ISSB/CSRD/etc.).
DISCLOSURE_TOPICS = [
    ("governance", "Governance of sustainability topics"),
    ("strategy", "Strategy and material topics"),
    ("risk_management", "Sustainability risk management process"),
    ("metrics_targets", "Metrics and targets"),
    ("emissions", "Emissions inventory (scopes covered stated)"),
    ("energy", "Energy consumption"),
    ("water", "Water use"),
    ("waste", "Waste generated and diverted"),
    ("workforce", "Workforce / social metrics"),
    ("methodology", "Methodology, boundaries and factor sources"),
]
DISCLOSURE_STATUSES = ("done", "in_progress", "not_started", "n/a")


def _unavailable(reason):
    return {"value": None, "available": False, "reason": reason}


def _check_no_secrets(obj, where="input"):
    if isinstance(obj, dict):
        for k, v in obj.items():
            if str(k).lower() in SECRET_KEYS and v not in (None, ""):
                raise ValueError(f"{where}: field {k!r} looks like a "
                                 "secret value; references only")
            _check_no_secrets(v, where)
    elif isinstance(obj, list):
        for item in obj:
            _check_no_secrets(item, where)


def load_esg(path):
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError("ESG file must be a JSON object")
    _check_no_secrets(data, str(path))
    out = {"_label": data.get("_label"),
           "activity": data.get("activity") or [],
           "resources": data.get("resources") or [],
           "goals": data.get("goals") or [],
           "disclosures": data.get("disclosures") or []}
    for key, val in out.items():
        if key != "_label" and not isinstance(val, list):
            raise ValueError(f"{key} must be a list")
    return out


def emissions_inventory(data):
    """activity_amount x factor per record; factor+citation required."""
    rows, excluded = [], []
    by_scope, by_category, by_period = defaultdict(float), \
        defaultdict(float), defaultdict(float)
    for rec in data["activity"]:
        rid = rec.get("id")
        missing = [f for f in ("activity_amount", "factor",
                               "factor_source") if rec.get(f) is None]
        if missing:
            excluded.append({"id": rid, "reason":
                             f"missing {', '.join(missing)}; no built-in "
                             "factor is substituted"})
            continue
        amount, factor = float(rec["activity_amount"]), float(rec["factor"])
        if amount < 0 or factor < 0:
            raise ValueError(f"activity {rid}: amount and factor must "
                             "be >= 0")
        unit = rec.get("activity_unit")
        factor_unit = rec.get("factor_unit") or ""
        unit_warning = None
        if unit and factor_unit and unit.lower() not in factor_unit.lower():
            unit_warning = (f"activity_unit {unit!r} not found in "
                            f"factor_unit {factor_unit!r}; check units "
                            "before quoting")
        kg = amount * factor
        row = {"id": rid, "scope": rec.get("scope"),
               "category": rec.get("category"),
               "period": rec.get("period"),
               "activity_amount": amount, "activity_unit": unit,
               "factor": factor, "factor_unit": factor_unit or None,
               "factor_source": rec["factor_source"],
               "emissions_kg_co2e_estimate": round(kg, 4),
               "estimate": True}
        if unit_warning:
            row["unit_warning"] = unit_warning
        rows.append(row)
        by_scope[rec.get("scope") or "(missing)"] += kg
        by_category[rec.get("category") or "(missing)"] += kg
        by_period[rec.get("period") or "(missing)"] += kg
    total = sum(r["emissions_kg_co2e_estimate"] for r in rows)
    return {
        "estimate": True,
        "basis": "user-supplied activity x user-supplied factor, each "
                 "factor cited in factor_source; no built-in factors",
        "record_count": len(data["activity"]),
        "included_count": len(rows),
        "excluded": excluded,
        "total_kg_co2e_estimate": round(total, 4) if rows else
        _unavailable("no activity records with amount, factor and "
                     "factor_source"),
        "total_t_co2e_estimate": round(total / 1000, 6) if rows else
        _unavailable("no included records"),
        "by_scope_kg": {k: round(v, 4) for k, v in sorted(by_scope.items())},
        "by_category_kg": {k: round(v, 4)
                           for k, v in sorted(by_category.items())},
        "by_period_kg": {k: round(v, 4)
                         for k, v in sorted(by_period.items())},
        "records": rows,
        "note": "Estimate only: quality depends entirely on the "
                "activity data and factors supplied. Scopes/categories "
                "are as labelled by the user, not verified."}


def resource_tracking(data):
    """Energy/water/waste totals by type+unit+period, as supplied."""
    totals = defaultdict(float)
    counts = Counter()
    missing = []
    for rec in data["resources"]:
        if rec.get("amount") is None or not rec.get("type") \
                or not rec.get("unit"):
            missing.append({"id": rec.get("id"), "reason":
                            "missing type, amount or unit"})
            continue
        key = (rec["type"], rec["unit"], rec.get("period") or "(missing)")
        totals[key] += float(rec["amount"])
        counts[rec["type"]] += 1
    return {"record_count": len(data["resources"]),
            "by_type_counts": dict(counts),
            "totals": [{"type": t, "unit": u, "period": p,
                        "total": round(v, 4)}
                       for (t, u, p), v in sorted(totals.items())],
            "excluded_missing_fields": missing,
            "note": "Amounts summed only within same type+unit+period; "
                    "no unit conversion is performed or assumed."}


def goals_progress(data):
    rows = []
    for g in data["goals"]:
        base, target, current = g.get("baseline"), g.get("target"), \
            g.get("current")
        direction = g.get("direction") or "reduce"
        if direction not in ("reduce", "increase"):
            raise ValueError(f"goal {g.get('id')}: direction must be "
                             "reduce or increase")
        if base is None or target is None or current is None:
            missing = [f for f, v in (("baseline", base), ("target", target),
                                      ("current", current)) if v is None]
            progress = _unavailable(f"missing {', '.join(missing)}")
        elif target == base:
            progress = _unavailable("target equals baseline; progress "
                                    "undefined")
        else:
            pct = 100 * (current - base) / (target - base)
            progress = {"value": round(pct, 2), "available": True,
                        "unit": "percent of baseline->target distance",
                        "met": pct >= 100}
        rows.append({"id": g.get("id"), "name": g.get("name"),
                     "metric": g.get("metric"), "unit": g.get("unit"),
                     "direction": direction, "baseline": base,
                     "baseline_period": g.get("baseline_period"),
                     "target": target, "target_date": g.get("target_date"),
                     "current": current,
                     "current_period": g.get("current_period"),
                     "progress_pct": progress})
    return {"goal_count": len(rows), "goals": rows,
            "note": "Progress is arithmetic on user-supplied values; "
                    "whether baseline/current are measured consistently "
                    "is not verified here."}


def disclosure_checklist(data):
    supplied = {}
    for d in data["disclosures"]:
        status = d.get("status")
        if status is not None and status not in DISCLOSURE_STATUSES:
            raise ValueError(f"disclosure {d.get('topic')}: status must "
                             f"be one of {DISCLOSURE_STATUSES} or null")
        supplied[d.get("topic")] = d
    rows = []
    for topic, label in DISCLOSURE_TOPICS:
        d = supplied.get(topic)
        if d is None or d.get("status") is None:
            status = _unavailable("no status supplied for this topic")
        else:
            status = {"value": d["status"], "available": True}
        rows.append({"topic": topic, "label": label, "status": status,
                     "reference": (d or {}).get("reference")})
    unknown = [t for t in supplied
               if t not in {topic for topic, _ in DISCLOSURE_TOPICS}]
    done = sum(1 for r in rows
               if r["status"].get("value") == "done")
    return {"topics": rows, "done_count": done,
            "topic_count": len(rows),
            "unknown_topics_supplied": unknown,
            "note": "Generic topic checklist only. 'Done' is the user's "
                    "own status; this is not compliance with GRI, ISSB, "
                    "CSRD or any other framework."}


def full_report(data):
    return {"emissions": emissions_inventory(data),
            "resources": resource_tracking(data),
            "goals": goals_progress(data),
            "disclosures": disclosure_checklist(data)}


def render_markdown(data):
    r = full_report(data)
    e = r["emissions"]
    lines = ["# Sustainability / ESG Summary", ""]
    if data.get("_label"):
        lines += [f"> Data label: {data['_label']}", ""]
    total = e["total_t_co2e_estimate"]
    lines += [f"Emissions estimate: "
              f"{total if not isinstance(total, dict) else 'unavailable'}"
              f" tCO2e (user-supplied activity x user-supplied, cited "
              f"factors; {e['included_count']}/{e['record_count']} "
              f"records included, excluded: "
              f"{[x['id'] for x in e['excluded']]})",
              f"By scope (kg): {e['by_scope_kg']}", "",
              "Resources:"]
    for t in r["resources"]["totals"]:
        lines.append(f"- {t['type']}: {t['total']} {t['unit']} "
                     f"({t['period']})")
    lines += ["", "Goals:"]
    for g in r["goals"]["goals"]:
        p = g["progress_pct"]
        lines.append(f"- {g['id']} {g['name']}: "
                     f"{p['value'] if p['available'] else 'unavailable'}"
                     f"{'% progress' if p['available'] else ''}")
    lines += ["", f"Disclosure checklist: {r['disclosures']['done_count']}"
              f"/{r['disclosures']['topic_count']} topics marked done "
              "(generic checklist, not framework compliance).", "",
              "All emission figures are estimates from user-supplied "
              "factors; no built-in factors, no assurance."]
    return "\n".join(lines) + "\n"
