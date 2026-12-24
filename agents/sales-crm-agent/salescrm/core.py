"""Pipeline math: scoring, forecast, velocity, follow-ups, stale flags,
conversion, activity summary. Every metric states its inputs; a metric
whose inputs are absent returns available=False with a reason."""
from __future__ import annotations

import statistics
from collections import Counter, defaultdict
from datetime import date

from .ingest import OPEN_STAGES, STAGES, STAGE_PROBABILITY


def _r(x, nd=2):
    return round(x, nd) if x is not None else None


def _unavailable(reason):
    return {"value": None, "available": False, "reason": reason}


def probability_of(deal):
    """(probability, basis) — explicit probability wins, else stage default."""
    if deal.get("probability") is not None:
        return deal["probability"], "supplied"
    if deal.get("stage") in STAGE_PROBABILITY:
        return STAGE_PROBABILITY[deal["stage"]], "stage_default"
    return None, "unavailable: no stage or probability"


def is_open(deal):
    return deal.get("stage") in OPEN_STAGES


def _last_touch(deal):
    for f in ("last_activity_date", "updated_date", "created_date"):
        if deal.get(f):
            return deal[f], f
    return None, None


# ---------------------------------------------------------------- scoring
SCORING_RULES = {
    "value_max_25": ">=50000:25 >=20000:20 >=10000:15 >=5000:10 >=1000:5 >0:2",
    "employees_max_15": ">=500:15 >=100:12 >=50:9 >=10:6 >=1:3",
    "engagement_max_25": "engagement_score(0-100)/4, else activity_count "
                         ">=10:25 >=5:18 >=3:12 >=1:6",
    "completeness_max_15": "email 5 + company 5 + contact name 5",
    "recency_max_20": "last touch <=2d:20 <=7d:15 <=14d:10 <=30d:5 else 0",
    "grades": ">=75 A/hot, >=55 B/warm, >=35 C/nurture, else D/cold",
    "missing_input": "scores 0 for that component and is listed in "
                     "missing_inputs; it is never estimated",
}


def score_lead(deal, as_of: date) -> dict:
    parts, missing = {}, []
    v = deal.get("value")
    if v is None:
        parts["value"] = 0; missing.append("value")
    else:
        parts["value"] = (25 if v >= 50000 else 20 if v >= 20000 else
                          15 if v >= 10000 else 10 if v >= 5000 else
                          5 if v >= 1000 else 2 if v > 0 else 0)
    e = deal.get("employees")
    if e is None:
        parts["employees"] = 0; missing.append("employees")
    else:
        parts["employees"] = (15 if e >= 500 else 12 if e >= 100 else
                              9 if e >= 50 else 6 if e >= 10 else
                              3 if e >= 1 else 0)
    if deal.get("engagement_score") is not None:
        parts["engagement"] = round(
            min(max(deal["engagement_score"], 0), 100) / 4, 1)
        basis = "engagement_score"
    elif deal.get("activity_count") is not None:
        a = deal["activity_count"]
        parts["engagement"] = (25 if a >= 10 else 18 if a >= 5 else
                               12 if a >= 3 else 6 if a >= 1 else 0)
        basis = "activity_count"
    else:
        parts["engagement"] = 0; missing.append("engagement_score/activity_count")
        basis = "unavailable"
    parts["completeness"] = sum(5 for f in ("email", "company", "name")
                                if deal.get(f))
    for f in ("email", "company", "name"):
        if not deal.get(f):
            missing.append(f)
    touch, touch_field = _last_touch(deal)
    if touch is None:
        parts["recency"] = 0; missing.append("last_activity_date")
        age = None
    else:
        age = (as_of - touch).days
        parts["recency"] = (20 if age <= 2 else 15 if age <= 7 else
                            10 if age <= 14 else 5 if age <= 30 else 0)
    total = round(sum(parts.values()), 1)
    grade = ("A" if total >= 75 else "B" if total >= 55 else
             "C" if total >= 35 else "D")
    temp = {"A": "hot", "B": "warm", "C": "nurture", "D": "cold"}[grade]
    return {"id": deal["id"], "name": deal.get("name"),
            "company": deal.get("company"), "stage": deal.get("stage"),
            "source": deal.get("source"), "value": deal.get("value"),
            "score": total, "grade": grade, "temperature": temp,
            "components": parts, "engagement_basis": basis,
            "days_since_last_touch": age, "last_touch_field": touch_field,
            "missing_inputs": missing,
            "closed": deal.get("stage") in ("won", "lost")}


def score_leads(deals, as_of, min_score=None, open_only=True):
    scored = [score_lead(d, as_of) for d in deals
              if not open_only or is_open(d)]
    scored.sort(key=lambda s: -s["score"])
    if min_score is not None:
        scored = [s for s in scored if s["score"] >= min_score]
    return {"as_of": as_of.isoformat(), "rules": SCORING_RULES,
            "scored_open_leads": len(scored) if open_only else None,
            "leads": scored}


# ---------------------------------------------------------------- pipeline
def pipeline(deals, as_of):
    by_stage = {}
    for stage in STAGES:
        rows = [d for d in deals if d.get("stage") == stage]
        vals = [d["value"] for d in rows if d.get("value") is not None]
        weighted = sum(d["value"] * probability_of(d)[0] for d in rows
                       if d.get("value") is not None
                       and probability_of(d)[0] is not None)
        ages = [(as_of - d["created_date"]).days for d in rows
                if d.get("created_date")]
        by_stage[stage] = {
            "deals": len(rows), "value": _r(sum(vals)) if vals else None,
            "deals_missing_value": len(rows) - len(vals),
            "weighted_value": _r(weighted),
            "stage_probability_default": STAGE_PROBABILITY[stage],
            "avg_days_since_created": _r(statistics.mean(ages), 1)
            if ages else None,
            "note": "age since created, not time-in-stage (no stage-entry "
                    "dates in input)" if ages else
                    "unavailable: no created_date",
        }
    unknown = [d for d in deals if d.get("stage") not in STAGES]
    open_deals = [d for d in deals if is_open(d)]
    return {"as_of": as_of.isoformat(), "stages": by_stage,
            "open_deals": len(open_deals),
            "deals_with_unknown_or_missing_stage": len(unknown),
            "total_deals": len(deals)}


def weighted_forecast(deals):
    open_deals = [d for d in deals if is_open(d)]
    usable = [d for d in open_deals if d.get("value") is not None
              and probability_of(d)[0] is not None]
    if not usable:
        return {"weighted_forecast": _unavailable(
                    "no open deals with both value and stage/probability"),
                "open_deals": len(open_deals)}
    by_month, no_date = defaultdict(float), 0
    for d in usable:
        w = d["value"] * probability_of(d)[0]
        if d.get("expected_close_date"):
            by_month[d["expected_close_date"].strftime("%Y-%m")] += w
        else:
            no_date += 1
    won = [d for d in deals if d.get("stage") == "won"
           and d.get("value") is not None]
    return {
        "method": "sum(value x probability) over open deals; probability is "
                  "the supplied value when present, else the stage default "
                  "(new .05, contacted .10, qualified .25, proposal .50, "
                  "negotiation .75). An estimate, not a commitment.",
        "weighted_forecast": _r(sum(d["value"] * probability_of(d)[0]
                                    for d in usable)),
        "unweighted_open_pipeline": _r(sum(d["value"] for d in usable)),
        "open_deals": len(open_deals),
        "open_deals_in_forecast": len(usable),
        "open_deals_excluded_missing_value_or_stage":
            len(open_deals) - len(usable),
        "probability_basis_counts": dict(Counter(
            probability_of(d)[1] for d in usable)),
        "weighted_by_expected_close_month":
            {k: _r(v) for k, v in sorted(by_month.items())},
        "forecast_deals_missing_expected_close_date": no_date,
        "won_value_closed": _r(sum(d["value"] for d in won)) if won else None,
    }


def deal_velocity(deals):
    won = [d for d in deals if d.get("stage") == "won"]
    lost = [d for d in deals if d.get("stage") == "lost"]
    cycles = [(d["close_date"] - d["created_date"]).days for d in won
              if d.get("close_date") and d.get("created_date")
              and d["close_date"] >= d["created_date"]]
    out = {"won": len(won), "lost": len(lost)}
    out["win_rate_pct"] = (
        {"value": _r(len(won) / (len(won) + len(lost)) * 100), "available": True,
         "basis": "won / (won + lost), closed deals only"}
        if won or lost else _unavailable("no won or lost deals in input"))
    out["avg_sales_cycle_days"] = (
        {"value": _r(statistics.mean(cycles), 1), "available": True,
         "median_days": statistics.median(cycles), "n": len(cycles),
         "basis": "close_date - created_date for won deals with both dates"}
        if cycles else _unavailable(
            "no won deals with both created_date and close_date"))
    open_vals = [d["value"] for d in deals if is_open(d)
                 and d.get("value") is not None]
    out["avg_open_deal_value"] = (
        {"value": _r(statistics.mean(open_vals)), "available": True,
         "n": len(open_vals)} if open_vals else
        _unavailable("no open deals with a value"))
    if cycles and (won or lost) and open_vals:
        velocity = (len(open_vals) * statistics.mean(open_vals)
                    * (len(won) / (len(won) + len(lost)))
                    / statistics.mean(cycles))
        out["pipeline_velocity_per_day"] = {
            "value": _r(velocity), "available": True,
            "formula": "(open deals with value x avg open value x win rate) "
                       "/ avg sales cycle days",
            "caveat": "historical win rate and cycle applied to today's "
                      "pipeline; an estimate that breaks if mix shifts"}
    else:
        out["pipeline_velocity_per_day"] = _unavailable(
            "needs open deal values, at least one closed deal, and won "
            "deals with created+close dates")
    return out


# ------------------------------------------------------- follow-up / stale
def followups(deals, as_of, upcoming_days=7):
    due, upcoming, no_date = [], [], 0
    for d in deals:
        if not is_open(d):
            continue
        fd = d.get("next_follow_up_date")
        if fd is None:
            no_date += 1
            continue
        row = {"id": d["id"], "name": d.get("name"),
               "company": d.get("company"), "stage": d.get("stage"),
               "value": d.get("value"), "owner": d.get("owner"),
               "next_follow_up_date": fd.isoformat()}
        if fd <= as_of:
            row["days_overdue"] = (as_of - fd).days
            due.append(row)
        elif (fd - as_of).days <= upcoming_days:
            row["days_until_due"] = (fd - as_of).days
            upcoming.append(row)
    due.sort(key=lambda r: (-r["days_overdue"], -(r["value"] or 0)))
    upcoming.sort(key=lambda r: r["days_until_due"])
    return {"as_of": as_of.isoformat(), "due_now": due,
            "due_count": len(due), "upcoming_within_days": upcoming_days,
            "upcoming": upcoming,
            "open_deals_without_follow_up_date": no_date,
            "note": "deals without a follow-up date cannot be scheduled "
                    "from this data; they are counted, not guessed"}


def stale_deals(deals, as_of, stale_days=14):
    flagged = []
    for d in deals:
        if not is_open(d):
            continue
        touch, field = _last_touch(d)
        reasons = []
        age = (as_of - touch).days if touch else None
        if touch is None:
            reasons.append("no activity/updated/created date - age unknown")
        elif age > stale_days:
            reasons.append(f"no touch in {age} days (>{stale_days})")
        if d.get("next_follow_up_date") and d["next_follow_up_date"] < as_of:
            reasons.append("follow-up overdue by "
                           f"{(as_of - d['next_follow_up_date']).days} days")
        if (d.get("expected_close_date")
                and d["expected_close_date"] < as_of):
            reasons.append("expected close date has passed "
                           f"({d['expected_close_date'].isoformat()})")
        if reasons:
            flagged.append({"id": d["id"], "name": d.get("name"),
                            "company": d.get("company"),
                            "stage": d.get("stage"), "value": d.get("value"),
                            "days_since_last_touch": age,
                            "last_touch_field": field, "reasons": reasons})
    flagged.sort(key=lambda r: -(r["days_since_last_touch"] or 10**9))
    return {"as_of": as_of.isoformat(), "stale_threshold_days": stale_days,
            "stale_count": len(flagged), "stale": flagged}


# -------------------------------------------------------------- conversion
def conversion(deals):
    # Stage snapshot: a deal currently at stage S (or won) is counted as
    # having reached every stage up to S. Lost deals are excluded from
    # stage conversion because the stage they reached is not in the input.
    reached = {}
    eligible = [d for d in deals if d.get("stage") in OPEN_STAGES + ["won"]]
    for i, stage in enumerate(OPEN_STAGES + ["won"]):
        reached[stage] = sum(
            1 for d in eligible
            if (OPEN_STAGES + ["won"]).index(d["stage"]) >= i)
    stage_rows, prev = [], None
    for stage in OPEN_STAGES + ["won"]:
        stage_rows.append({
            "stage": stage, "reached_at_least": reached[stage],
            "conversion_from_previous_pct":
                _r(reached[stage] / prev * 100) if prev else None})
        prev = reached[stage]
    by_source = {}
    for src in sorted({d.get("source") or "(missing source)" for d in deals}):
        rows = [d for d in deals
                if (d.get("source") or "(missing source)") == src]
        won = sum(1 for d in rows if d.get("stage") == "won")
        lost = sum(1 for d in rows if d.get("stage") == "lost")
        qual_plus = sum(1 for d in rows if d.get("stage") in
                        ("qualified", "proposal", "negotiation", "won"))
        open_rows = [d for d in rows if is_open(d)
                     and d.get("value") is not None]
        by_source[src] = {
            "deals": len(rows), "won": won, "lost": lost,
            "open": sum(1 for d in rows if is_open(d)),
            "win_rate_closed_pct": _r(won / (won + lost) * 100)
            if (won + lost) else None,
            "win_rate_note": None if (won + lost) else
            "unavailable: no closed deals from this source",
            "qualified_or_beyond_pct_of_all": _r(qual_plus / len(rows) * 100)
            if rows else None,
            "open_pipeline_value": _r(sum(d["value"] for d in open_rows)),
            "weighted_open_value": _r(sum(
                d["value"] * probability_of(d)[0] for d in open_rows
                if probability_of(d)[0] is not None)),
        }
    return {
        "method": "current-stage snapshot: a deal at stage S counts as "
                  "having reached all earlier stages; lost deals excluded "
                  "from stage conversion (stage reached unknown). This is "
                  "not a historical funnel - that needs stage-history data.",
        "by_stage": stage_rows,
        "lost_deals_excluded_from_stage_conversion":
            sum(1 for d in deals if d.get("stage") == "lost"),
        "by_source": by_source,
    }


def activity_summary(deals, activities):
    if activities is None:
        return {"available": False,
                "reason": "no activity log supplied (--activities file or "
                          "store); activity is not inferred from deal rows"}
    by_deal = defaultdict(list)
    for a in activities:
        if a.get("deal_id"):
            by_deal[str(a["deal_id"])].append(a)
    deal_ids = {str(d["id"]) for d in deals}
    return {
        "available": True, "activities": len(activities),
        "by_type": dict(Counter(a.get("type") or "(missing type)"
                                for a in activities)),
        "deals_with_activity": len(deal_ids & set(by_deal)),
        "deals_without_activity": len(deal_ids - set(by_deal)),
        "activities_for_unknown_deal_ids":
            sum(1 for a in activities
                if a.get("deal_id") and str(a["deal_id"]) not in deal_ids),
        "last_activity_per_deal": {
            did: max(a["date"] for a in rows if a.get("date")).isoformat()
            for did, rows in sorted(by_deal.items())
            if any(a.get("date") for a in rows)},
    }
