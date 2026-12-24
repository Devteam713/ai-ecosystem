"""Enterprise risk register core: scoring, controls, KRIs, appetite,
heat map, review cycles. Stdlib only, no network, no connectors.

All inputs are user-supplied JSON. Missing fields are reported as
unavailable with a reason, never invented. Scores are likelihood x
impact on 1-5 scales supplied by the user; this module does not assess
whether those ratings are right.
"""
from __future__ import annotations

import json
from collections import Counter
from datetime import date, timedelta
from pathlib import Path

BANDS = [(17, "extreme"), (10, "high"), (5, "medium"), (1, "low")]
SECRET_KEYS = {"password", "secret", "token", "api_key", "private_key", "seed"}


def _unavailable(reason):
    return {"value": None, "available": False, "reason": reason}


def _check_no_secrets(obj, where="input"):
    if isinstance(obj, dict):
        for k, v in obj.items():
            if str(k).lower() in SECRET_KEYS and v not in (None, ""):
                raise ValueError(
                    f"{where}: field {k!r} looks like a secret value; "
                    "store a reference instead, never the value")
            _check_no_secrets(v, where)
    elif isinstance(obj, list):
        for item in obj:
            _check_no_secrets(item, where)


def load_register(path):
    """Load and lightly validate a risk register JSON file."""
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError("register file must be a JSON object")
    _check_no_secrets(data, str(path))
    out = {"_label": data.get("_label"),
           "risks": data.get("risks") or [],
           "controls": data.get("controls") or [],
           "kris": data.get("kris") or [],
           "appetite": data.get("appetite") or {}}
    for key in ("risks", "controls", "kris"):
        if not isinstance(out[key], list):
            raise ValueError(f"{key} must be a list")
    if not isinstance(out["appetite"], dict):
        raise ValueError("appetite must be an object mapping category -> "
                         "max residual score")
    return out


def band(score):
    for floor, name in BANDS:
        if score >= floor:
            return name
    return "low"


def _rating(value, field, risk_id):
    if value is None:
        return None
    if isinstance(value, bool) or not isinstance(value, (int, float)) \
            or int(value) != value or not 1 <= value <= 5:
        raise ValueError(f"risk {risk_id}: {field} must be an integer 1-5, "
                         f"got {value!r}")
    return int(value)


def score_risk(risk):
    """Inherent and residual score for one risk dict."""
    rid = risk.get("id") or "(no id)"
    like = _rating(risk.get("likelihood"), "likelihood", rid)
    imp = _rating(risk.get("impact"), "impact", rid)
    if like is None or imp is None:
        missing = [f for f, v in (("likelihood", like), ("impact", imp))
                   if v is None]
        inherent = _unavailable(f"missing {', '.join(missing)}")
    else:
        s = like * imp
        inherent = {"value": s, "available": True, "likelihood": like,
                    "impact": imp, "band": band(s)}
    rl = _rating(risk.get("residual_likelihood"), "residual_likelihood", rid)
    ri = _rating(risk.get("residual_impact"), "residual_impact", rid)
    if rl is None or ri is None:
        missing = [f for f, v in (("residual_likelihood", rl),
                                  ("residual_impact", ri)) if v is None]
        residual = _unavailable(
            f"missing {', '.join(missing)}; residual is not assumed "
            "equal to inherent")
    else:
        s = rl * ri
        residual = {"value": s, "available": True, "likelihood": rl,
                    "impact": ri, "band": band(s)}
    return {"id": risk.get("id"), "title": risk.get("title"),
            "category": risk.get("category"), "owner": risk.get("owner"),
            "status": risk.get("status"),
            "inherent": inherent, "residual": residual,
            "control_ids": list(risk.get("control_ids") or []),
            "missing_fields": [f for f in
                               ("id", "title", "category", "owner", "status")
                               if not risk.get(f)]}


def register_summary(reg):
    scored = [score_risk(r) for r in reg["risks"]]
    return {
        "risk_count": len(scored),
        "by_category": dict(Counter(s["category"] or "(missing)"
                                    for s in scored)),
        "by_status": dict(Counter(s["status"] or "(missing)"
                                  for s in scored)),
        "inherent_bands": dict(Counter(
            s["inherent"]["band"] if s["inherent"]["available"]
            else "unavailable" for s in scored)),
        "residual_bands": dict(Counter(
            s["residual"]["band"] if s["residual"]["available"]
            else "unavailable" for s in scored)),
        "risks_without_controls": [s["id"] for s in scored
                                   if not s["control_ids"]],
        "risks": scored,
        "note": "Scores are user-supplied likelihood x impact (1-5 each); "
                "bands: 1-4 low, 5-9 medium, 10-16 high, 17-25 extreme.",
    }


def controls_mapping(reg):
    controls = {c.get("id"): c for c in reg["controls"] if c.get("id")}
    mapped = {cid: [] for cid in controls}
    unknown_refs = []
    for risk in reg["risks"]:
        for cid in risk.get("control_ids") or []:
            if cid in mapped:
                mapped[cid].append(risk.get("id"))
            else:
                unknown_refs.append({"risk_id": risk.get("id"),
                                     "control_id": cid})
    return {
        "control_count": len(reg["controls"]),
        "controls": [{"id": c.get("id"), "name": c.get("name"),
                      "type": c.get("type"), "owner": c.get("owner"),
                      "effectiveness": c.get("effectiveness")
                      if c.get("effectiveness") is not None
                      else _unavailable("effectiveness not supplied; "
                                        "not assessed here"),
                      "risk_ids": mapped.get(c.get("id"), [])}
                     for c in reg["controls"]],
        "unmapped_controls": [cid for cid, rids in mapped.items() if not rids],
        "unknown_control_refs": unknown_refs,
        "risks_without_controls": [r.get("id") for r in reg["risks"]
                                   if not (r.get("control_ids") or [])],
    }


def kri_status(reg):
    out = []
    for kri in reg["kris"]:
        value, amber, red = kri.get("value"), kri.get("amber"), kri.get("red")
        direction = kri.get("direction") or "higher_worse"
        if direction not in ("higher_worse", "lower_worse"):
            raise ValueError(f"KRI {kri.get('id')}: direction must be "
                             "higher_worse or lower_worse")
        if value is None or amber is None or red is None:
            missing = [f for f, v in (("value", value), ("amber", amber),
                                      ("red", red)) if v is None]
            status = _unavailable(f"missing {', '.join(missing)}")
        elif direction == "higher_worse":
            status = {"value": "red" if value >= red else
                      "amber" if value >= amber else "green",
                      "available": True}
        else:
            status = {"value": "red" if value <= red else
                      "amber" if value <= amber else "green",
                      "available": True}
        out.append({"id": kri.get("id"), "name": kri.get("name"),
                    "risk_id": kri.get("risk_id"), "value": value,
                    "unit": kri.get("unit"), "amber": amber, "red": red,
                    "direction": direction, "status": status})
    return {"kri_count": len(out),
            "by_status": dict(Counter(
                k["status"]["value"] if k["status"]["available"]
                else "unavailable" for k in out)),
            "kris": out}


def appetite_check(reg):
    """Residual score vs user-supplied max per category."""
    appetite = reg["appetite"]
    breaches, within, unassessed = [], [], []
    for risk in reg["risks"]:
        scored = score_risk(risk)
        cat = risk.get("category")
        limit = appetite.get(cat) if cat else None
        if limit is None:
            unassessed.append({"id": risk.get("id"), "category": cat,
                               "reason": "no appetite threshold supplied "
                                         "for this category"})
        elif not scored["residual"]["available"]:
            unassessed.append({"id": risk.get("id"), "category": cat,
                               "reason": scored["residual"]["reason"]})
        elif scored["residual"]["value"] > limit:
            breaches.append({"id": risk.get("id"), "category": cat,
                             "residual": scored["residual"]["value"],
                             "appetite_max": limit})
        else:
            within.append(risk.get("id"))
    return {"appetite": appetite, "breaches": breaches,
            "within_appetite": within, "unassessed": unassessed,
            "note": "Appetite thresholds are user-supplied; absence means "
                    "unassessed, not acceptable."}


def heatmap(reg):
    """5x5 likelihood x impact counts, inherent and residual."""
    def grid(like_key, imp_key):
        cells = {f"{l}x{i}": 0 for l in range(1, 6) for i in range(1, 6)}
        excluded = []
        for risk in reg["risks"]:
            like = _rating(risk.get(like_key), like_key, risk.get("id"))
            imp = _rating(risk.get(imp_key), imp_key, risk.get("id"))
            if like is None or imp is None:
                excluded.append(risk.get("id"))
            else:
                cells[f"{like}x{imp}"] += 1
        return {"cells_likelihood_x_impact": cells,
                "excluded_missing_rating": excluded}
    return {"inherent": grid("likelihood", "impact"),
            "residual": grid("residual_likelihood", "residual_impact")}


def _parse_date(value, field, rid):
    try:
        return date.fromisoformat(str(value)[:10])
    except ValueError:
        raise ValueError(f"risk {rid}: {field} must be ISO date, "
                         f"got {value!r}") from None


def review_cycles(reg, as_of=None):
    today = _parse_date(as_of, "as_of", "-") if as_of else date.today()
    rows = []
    for risk in reg["risks"]:
        last, interval = risk.get("last_review"), \
            risk.get("review_interval_days")
        if not last or interval is None:
            missing = [f for f, v in (("last_review", last),
                                      ("review_interval_days", interval))
                       if not v]
            rows.append({"id": risk.get("id"),
                         "next_review": _unavailable(
                             f"missing {', '.join(missing)}")})
            continue
        due = _parse_date(last, "last_review", risk.get("id")) + \
            timedelta(days=int(interval))
        rows.append({"id": risk.get("id"), "last_review": last,
                     "review_interval_days": int(interval),
                     "next_review": due.isoformat(),
                     "overdue": due < today,
                     "days_until_due": (due - today).days})
    return {"as_of": today.isoformat(), "reviews": rows,
            "overdue": [r["id"] for r in rows if r.get("overdue")],
            "unavailable": [r["id"] for r in rows
                            if isinstance(r.get("next_review"), dict)]}


def full_report(reg, as_of=None):
    return {"summary": register_summary(reg),
            "controls": controls_mapping(reg),
            "kris": kri_status(reg),
            "appetite": appetite_check(reg),
            "heatmap": heatmap(reg),
            "reviews": review_cycles(reg, as_of=as_of)}


def render_markdown(reg, as_of=None):
    r = full_report(reg, as_of=as_of)
    s = r["summary"]
    lines = ["# Enterprise Risk Report", ""]
    if reg.get("_label"):
        lines += [f"> Data label: {reg['_label']}", ""]
    lines += [f"Risks: {s['risk_count']}  |  inherent bands: "
              f"{s['inherent_bands']}  |  residual bands: "
              f"{s['residual_bands']}", "",
              "| ID | Title | Category | Inherent | Residual | Controls |",
              "|---|---|---|---|---|---|"]
    for risk in s["risks"]:
        inh = risk["inherent"]["value"] if risk["inherent"]["available"] \
            else "unavailable"
        res = risk["residual"]["value"] if risk["residual"]["available"] \
            else "unavailable"
        lines.append(f"| {risk['id']} | {risk['title']} | "
                     f"{risk['category']} | {inh} | {res} | "
                     f"{', '.join(risk['control_ids']) or 'none'} |")
    lines += ["", f"KRI status: {r['kris']['by_status']}",
              f"Appetite breaches: {[b['id'] for b in r['appetite']['breaches']]}"
              f" (unassessed: {len(r['appetite']['unassessed'])})",
              f"Overdue reviews: {r['reviews']['overdue']}", "",
              "Scores are user-supplied ratings multiplied; this report "
              "does not validate the ratings or control effectiveness."]
    return "\n".join(lines) + "\n"
