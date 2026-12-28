"""Purple-team exercise scoring over supplied records.

Distinct from detection-validation (per-case gap register) and
red-team-planner (RoE planning): whole-exercise detection/prevention
rates, authorization-reference fail-closed checks, lessons closure.
Executes no technique. Defensive, authorized-target only."""
from __future__ import annotations
from datetime import date
from .common import (UNAVAILABLE, clean_rows, counts, coverage, num,
                     rows_from, text)
AGENT = "purple-team-agent"
NEXT_ACTION = ("approval-gated: Erik reviews exercise findings and approves "
               "any detection/rule change outside this agent")

def _finish(synthetic, as_of, raw, rows, refused, invalid, dupes, fields,
            summary, items_key, items, queue, boundary, limits):
    return {
        "agent": AGENT,
        "data_label": ("SYNTHETIC sample data - not Erik's real data"
                       if synthetic else "supplied data"),
        "boundary": boundary,
        "approval_required": True,
        "executed": False,
        "as_of": as_of.isoformat(),
        "coverage": {"rows_supplied": len(raw), "rows_accepted": len(rows),
                     "rows_refused_secret_shaped": refused,
                     "rows_invalid": invalid, "duplicates_skipped": dupes,
                     "fields": coverage(rows, fields)},
        "summary": summary,
        items_key: items,
        "priority_queue": queue,
        "honest_limits": limits,
    }

def _dedupe(rows, *id_names):
    seen, kept, dupes = set(), [], 0
    for r in rows:
        key = (text(r, *id_names) or "").lower()
        if key and key in seen:
            dupes += 1
            continue
        if key:
            seen.add(key)
        kept.append(r)
    return kept, dupes

def _queue(items, key="id"):
    return [{"id": i.get(key, UNAVAILABLE),
             "priority_score": i["priority_score"],
             "flags": i.get("flags", []),
             "next_action": NEXT_ACTION}
            for i in sorted((i for i in items if i["priority_score"] > 0),
                            key=lambda i: -i["priority_score"])]

def analyze(data, as_of=None, synthetic=False):
    as_of = as_of or date.today()
    raw = rows_from(data, ("exercises", "records", "data"))
    rows, refused, invalid = clean_rows(raw)
    rows, dupes = _dedupe(rows, "id", "exercise_id")
    fields = {"id": ("id",), "authorization_ref": ("authorization_ref",),
              "planned_techniques": ("planned_techniques",),
              "detected": ("detected",), "prevented": ("prevented",),
              "lessons_total": ("lessons_total",),
              "lessons_closed": ("lessons_closed",)}
    items = []
    for r in rows:
        planned, detected, prevented = (num(r.get("planned_techniques")),
                                       num(r.get("detected")),
                                       num(r.get("prevented")))
        auth = text(r, "authorization_ref")
        status = (text(r, "status") or "").lower() or None
        det_rate = (round(100 * detected / planned, 2)
                    if planned and detected is not None and planned > 0
                    else None)
        prev_rate = (round(100 * prevented / planned, 2)
                     if planned and prevented is not None and planned > 0
                     else None)
        lt, lc = num(r.get("lessons_total")), num(r.get("lessons_closed"))
        open_lessons = (int(lt - lc) if lt is not None and lc is not None
                        else None)
        flags = []
        if not auth:
            flags.append("authorization_ref_missing")
        if det_rate is None and status == "completed":
            flags.append("detection_counts_unavailable")
        if det_rate is not None and det_rate < 70:
            flags.append("detection_rate_below_70")
        mttd = num(r.get("mean_time_to_detect_min"))
        if mttd is not None and mttd > 60:
            flags.append("mean_time_to_detect_over_60m")
        if open_lessons:
            flags.append("lessons_open")
        score = None
        if det_rate is not None and prev_rate is not None and lt:
            score = round(det_rate * 0.6 + prev_rate * 0.25
                          + 100 * (lc or 0) / lt * 0.15, 2)
        priority = round((200 if not auth else 0)
                         + ((100 - det_rate) if det_rate is not None else 0)
                         + 10 * (open_lessons or 0), 2)
        if status == "planned":
            priority = 0
        items.append({
            "id": text(r, "id", "exercise_id") or UNAVAILABLE,
            "title": text(r, "title", "name") or UNAVAILABLE,
            "status": status or UNAVAILABLE,
            "authorization_ref": auth or UNAVAILABLE,
            "planned_techniques": planned if planned is not None else UNAVAILABLE,
            "detection_rate_pct": det_rate if det_rate is not None else UNAVAILABLE,
            "prevention_rate_pct": prev_rate if prev_rate is not None else UNAVAILABLE,
            "mean_time_to_detect_min": mttd if mttd is not None else UNAVAILABLE,
            "lessons_open": open_lessons if open_lessons is not None else UNAVAILABLE,
            "exercise_score": score if score is not None else UNAVAILABLE,
            "score_basis": "detection x0.6 + prevention x0.25 + lessons-closed share x0.15; unavailable if any input missing",
            "flags": flags, "priority_score": priority})
    scored = [i for i in items if i["authorization_ref"] != UNAVAILABLE
              and isinstance(i["detection_rate_pct"], (int, float))]
    summary = {
        "exercises": len(items),
        "statuses": counts(i["status"] for i in items),
        "missing_authorization_ref": sum(
            1 for i in items if "authorization_ref_missing" in i["flags"]),
        "mean_detection_rate_pct_authorized_only": (
            round(sum(i["detection_rate_pct"] for i in scored) / len(scored), 2)
            if scored else UNAVAILABLE),
        "open_lessons_total": sum(i["lessons_open"] for i in items
                                  if isinstance(i["lessons_open"], int)),
    }
    return _finish(synthetic, as_of, raw, rows, refused, invalid, dupes,
                   fields, summary, "exercises", items, _queue(items),
                   "defensive, authorized-target only; supplied exercise "
                   "records only; no technique executed by this agent",
                   ["Scores supplied records only; cannot confirm an "
                    "exercise happened or detections fired as recorded.",
                    "Exercises without an authorization reference are "
                    "excluded from headline rates, never assumed authorized."])
