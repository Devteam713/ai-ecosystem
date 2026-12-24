"""Analytics over supplied awareness results. Results only: no sending,
no lure creation, no targeting. Rates need supplied denominators; absent
inputs return unavailable with a reason. People appear masked only.
"""
from __future__ import annotations

from collections import Counter, defaultdict
from datetime import date

from .ingest import _get, mask_person, parse_bool, parse_count


def unavailable(reason):
    return {"available": False, "value": None, "reason": reason}


def rate(numerator, denominator, num_name, den_name):
    if numerator is None:
        return unavailable(f"{num_name} count not supplied")
    if denominator is None:
        return unavailable(f"{den_name} count not supplied")
    if denominator == 0:
        return unavailable(f"{den_name} is 0; rate undefined")
    return {"available": True,
            "value": round(100.0 * numerator / denominator, 2),
            "numerator": numerator, "denominator": denominator}


def _campaign_rates(c):
    return {
        "open_rate_pct": rate(c["opened"], c["sent"], "opened", "sent"),
        "click_rate_pct": rate(c["clicked"], c["sent"], "clicked", "sent"),
        "click_to_open_pct": rate(c["clicked"], c["opened"],
                                  "clicked", "opened"),
        "report_rate_pct": rate(c["reported"], c["sent"],
                                "reported", "sent"),
        # Of people who either clicked or reported, share who reported.
        "resilience_pct": (
            rate(c["reported"],
                 (c["clicked"] + c["reported"])
                 if c["clicked"] is not None and c["reported"] is not None
                 else None,
                 "reported", "clicked+reported")),
    }


def _warnings(c):
    w = []
    for field in ("sent", "opened", "clicked", "reported"):
        if c[field] is not None and c[field] < 0:
            w.append(f"{field} is negative ({c[field]}); supplied as-is")
    if c["sent"] is not None:
        for field in ("opened", "clicked", "reported"):
            if c[field] is not None and c[field] > c["sent"]:
                w.append(f"{field} ({c[field]}) exceeds sent ({c['sent']}); "
                         "check source counts")
    return w


def _participant_rows(campaign):
    rows = []
    for p in campaign["participants"]:
        if not isinstance(p, dict):
            continue
        person = _get(p, "person_id", "employee_id", "user_id", "email",
                      "person", "employee")
        if person is None:
            continue
        clicks = parse_count(_get(p, "click_count", "clicks"))
        clicked = parse_bool(_get(p, "clicked", "did_click"))
        if clicked is None and clicks is not None:
            clicked = clicks > 0
        reported = parse_bool(_get(p, "reported", "did_report"))
        rows.append({
            "person_id": person,
            "department": _get(p, "department", "dept", "team"),
            "clicked": clicked,
            "clicks": clicks if clicks is not None
                      else (1 if clicked else 0 if clicked is not None
                            else None),
            "reported": reported,
            "campaign_id": campaign["campaign_id"],
        })
    return rows


def campaign_tracker(ds, repeat_threshold=2):
    if not ds["present"]["campaigns"] or not ds["campaigns"]:
        return {"available": False,
                "reason": "no campaigns section supplied; campaign "
                          "analytics unavailable"}
    campaigns = []
    for c in ds["campaigns"]:
        dept_rows = []
        for d in c["departments"]:
            if not isinstance(d, dict):
                continue
            dc = {"sent": parse_count(_get(d, "sent", "sent_count")),
                  "opened": parse_count(_get(d, "opened", "opened_count")),
                  "clicked": parse_count(_get(d, "clicked", "clicks")),
                  "reported": parse_count(_get(d, "reported", "reports"))}
            dept_rows.append({
                "department": _get(d, "department", "dept", "name")
                              or "unavailable",
                **dc, "rates": _campaign_rates(dc)})
        campaigns.append({
            "campaign_id": c["campaign_id"], "name": c["name"],
            "date": c["date"].isoformat() if c["date"] else None,
            "department": c["department"],
            "sent": c["sent"], "opened": c["opened"],
            "clicked": c["clicked"], "reported": c["reported"],
            "rates": _campaign_rates(c),
            "warnings": _warnings(c),
            "department_breakdown": dept_rows,
            "participant_rows_supplied": len(c["participants"]),
        })

    totals = {}
    for field in ("sent", "opened", "clicked", "reported"):
        vals = [c[field] for c in ds["campaigns"] if c[field] is not None]
        totals[field] = ({"available": True, "value": sum(vals),
                          "campaigns_included": len(vals),
                          "campaigns_missing": len(ds["campaigns"]) - len(vals)}
                         if vals else unavailable(f"no {field} counts supplied"))
    # Overall rates only over campaigns supplying both numerator and sent.
    overall = {}
    for field, key in (("opened", "open_rate_pct"),
                       ("clicked", "click_rate_pct"),
                       ("reported", "report_rate_pct")):
        pairs = [(c[field], c["sent"]) for c in ds["campaigns"]
                 if c[field] is not None and c["sent"]]
        if not pairs:
            overall[key] = unavailable(
                f"no campaign supplies both {field} and sent counts")
        else:
            r = rate(sum(a for a, _ in pairs), sum(b for _, b in pairs),
                     field, "sent")
            r["campaigns_included"] = len(pairs)
            overall[key] = r

    return {"available": True, "campaigns": campaigns, "totals": totals,
            "overall_rates": overall,
            "repeat_clickers": repeat_clickers(ds, repeat_threshold),
            "note": "Counts are operator-supplied results from an authorized "
                    "internal program. This tool sends nothing."}


def repeat_clickers(ds, threshold=2):
    rows = [r for c in ds["campaigns"] for r in _participant_rows(c)]
    known = [r for r in rows if r["clicked"] is not None]
    if not known:
        return {"available": False,
                "reason": "no participant-level click results supplied; "
                          "repeat-clicker flags unavailable (aggregate "
                          "counts cannot identify repeat behavior)"}
    by_person = defaultdict(list)
    for r in known:
        by_person[str(r["person_id"])].append(r)
    flagged, reporters = [], 0
    for person, rs in by_person.items():
        click_campaigns = sorted({r["campaign_id"] for r in rs if r["clicked"]})
        total_clicks = sum(r["clicks"] or 0 for r in rs if r["clicked"])
        if any(r["reported"] for r in rs):
            reporters += 1
        if len(click_campaigns) >= threshold:
            flagged.append({
                "person_masked": mask_person(person),
                "click_campaigns": len(click_campaigns),
                "campaign_ids": click_campaigns,
                "total_clicks": total_clicks,
                "departments": sorted({r["department"] for r in rs
                                       if r["department"]}) or ["unavailable"],
                "also_reported": any(r["reported"] for r in rs),
                "suggested_follow_up": "targeted refresher training "
                                       "(supportive, not punitive)",
            })
    flagged.sort(key=lambda x: (-x["click_campaigns"], x["person_masked"]))
    return {"available": True, "threshold_click_campaigns": threshold,
            "people_with_click_results": len(by_person),
            "people_who_reported_at_least_once": reporters,
            "flagged_count": len(flagged), "flagged": flagged,
            "note": "Identifiers masked (stable hash suffix for correlation "
                    "by the program owner). Flags prompt training support, "
                    "not discipline by themselves."}


def _completion(records, present, section, as_of):
    if not present or not records:
        return {"available": False,
                "reason": f"no {section} records supplied; tracking "
                          "unavailable"}
    known = [r for r in records if r["done"] is not None]
    unknown = len(records) - len(known)
    done = sum(1 for r in known if r["done"])

    def group(keyfn):
        buckets = defaultdict(list)
        for r in records:
            buckets[keyfn(r)].append(r)
        out = []
        for name in sorted(buckets):
            rs = buckets[name]
            k = [r for r in rs if r["done"] is not None]
            out.append({
                "group": name, "records": len(rs),
                "completed": sum(1 for r in k if r["done"]),
                "unknown_status": len(rs) - len(k),
                "completion_rate_pct": rate(
                    sum(1 for r in k if r["done"]), len(k),
                    "completed", "known-status records") if k else
                unavailable("no known-status records in group"),
            })
        return out

    overdue, no_due = [], 0
    for r in records:
        if r["done"]:
            continue
        if r["due_date"] is None:
            no_due += 1
        elif r["due_date"] < as_of:
            overdue.append({
                "person_masked": (mask_person(r["person_id"])
                                  if r["person_id"] is not None
                                  else "unavailable"),
                "department": r["department"] or "unavailable",
                "item": r["item"],
                "due_date": r["due_date"].isoformat(),
                "days_overdue": (as_of - r["due_date"]).days,
                "status_known": r["done"] is not None,
            })
    overdue.sort(key=lambda x: (-x["days_overdue"], x["person_masked"]))
    return {
        "available": True, "as_of": as_of.isoformat(),
        "records": len(records), "completed": done,
        "not_completed": len(known) - done, "unknown_status": unknown,
        "completion_rate_pct": rate(done, len(known), "completed",
                                    "known-status records") if known else
        unavailable("no records with known completion status"),
        "by_department": group(lambda r: r["department"] or "unavailable"),
        "by_item": group(lambda r: r["item"]),
        "overdue_count": len(overdue), "overdue": overdue,
        "incomplete_without_due_date": no_due,
        "note": "Unknown-status records are excluded from the rate "
                "denominator and counted separately, never assumed done "
                "or not done.",
    }


def training_tracking(ds, as_of):
    return _completion(ds["training"], ds["present"]["training"],
                       "training", as_of)


def policy_tracking(ds, as_of):
    return _completion(ds["policies"], ds["present"]["policies"],
                       "policy acknowledgment", as_of)


def content_calendar(ds, as_of):
    if not ds["present"]["calendar"] or not ds["calendar"]:
        return {"available": False,
                "reason": "no awareness content calendar supplied; "
                          "calendar analytics unavailable"}
    items = sorted(ds["calendar"],
                   key=lambda r: (r["date"] is None, r["date"] or date.min,
                                  r["topic"]))
    dated = [r for r in items if r["date"]]
    upcoming = [r for r in dated if r["date"] >= as_of]
    overdue_planned = [r for r in dated if r["date"] < as_of and
                       r["status"] in ("planned", "scheduled", "draft")]
    months = sorted({r["date"].strftime("%Y-%m") for r in dated})
    gaps = []
    if len(months) >= 2:
        y, m = map(int, months[0].split("-"))
        end = months[-1]
        while f"{y:04d}-{m:02d}" <= end:
            key = f"{y:04d}-{m:02d}"
            if key not in months:
                gaps.append(key)
            m += 1
            if m == 13:
                y, m = y + 1, 1

    def fmt(r):
        return {"date": r["date"].isoformat() if r["date"] else None,
                "topic": r["topic"], "channel": r["channel"] or "unavailable",
                "audience": r["audience"] or "unavailable",
                "status": r["status"] or "unavailable"}

    return {"available": True, "as_of": as_of.isoformat(),
            "items": [fmt(r) for r in items],
            "items_total": len(items), "items_without_date":
            len(items) - len(dated),
            "upcoming_count": len(upcoming),
            "next_upcoming": fmt(upcoming[0]) if upcoming else None,
            "overdue_planned": [fmt(r) for r in overdue_planned],
            "months_covered": months, "gap_months": gaps,
            "by_channel": dict(Counter(r["channel"] or "unavailable"
                                       for r in items)),
            "by_status": dict(Counter(r["status"] or "unavailable"
                                      for r in items))}


def _dept_points(ds):
    """(department, period, sent, clicked, reported, basis) rows."""
    points = []
    for c in ds["campaigns"]:
        period = c["date"].strftime("%Y-%m") if c["date"] else None
        if c["departments"]:
            for d in c["departments"]:
                if not isinstance(d, dict):
                    continue
                points.append((
                    _get(d, "department", "dept", "name") or "unavailable",
                    period,
                    parse_count(_get(d, "sent", "sent_count")),
                    parse_count(_get(d, "clicked", "clicks")),
                    parse_count(_get(d, "reported", "reports")),
                    "supplied department breakdown"))
        elif c["department"]:
            points.append((c["department"], period, c["sent"], c["clicked"],
                           c["reported"], "campaign department totals"))
        else:
            rows = _participant_rows(c)
            by_dept = defaultdict(list)
            for r in rows:
                if r["department"] and r["clicked"] is not None:
                    by_dept[r["department"]].append(r)
            for dept, rs in by_dept.items():
                points.append((
                    dept, period, len(rs),
                    sum(1 for r in rs if r["clicked"]),
                    sum(1 for r in rs if r["reported"])
                    if any(r["reported"] is not None for r in rs) else None,
                    "participant rows supplied"))
    return points


def department_risk_trend(ds, as_of, click_flag_pct=10.0,
                          training_flag_pct=90.0, policy_flag_pct=95.0):
    points = _dept_points(ds)
    usable = [p for p in points if p[2]]
    if not usable:
        return {"available": False,
                "reason": "no department-level campaign results supplied "
                          "(department breakdown, campaign department, or "
                          "participant departments); department risk trend "
                          "unavailable"}
    agg = {}
    for dept, period, sent, clicked, reported, basis in usable:
        key = (dept, period)
        cur = agg.setdefault(key, {"department": dept, "period": period,
                                   "sent": 0, "clicked": 0, "reported": 0,
                                   "clicked_known": True,
                                   "reported_known": True, "basis": basis})
        cur["sent"] += sent
        if clicked is None:
            cur["clicked_known"] = False
        else:
            cur["clicked"] += clicked
        if reported is None:
            cur["reported_known"] = False
        else:
            cur["reported"] += reported
    series = defaultdict(list)
    for (dept, period), cur in sorted(
            agg.items(), key=lambda kv: (kv[0][0], kv[0][1] or "")):
        click = rate(cur["clicked"] if cur["clicked_known"] else None,
                     cur["sent"], "clicked", "sent")
        report = rate(cur["reported"] if cur["reported_known"] else None,
                      cur["sent"], "reported", "sent")
        risk_index = (round(click["value"] - report["value"], 2)
                      if click["available"] and report["available"]
                      else None)
        series[dept].append({
            "period": period, "sent": cur["sent"],
            "clicked": cur["clicked"] if cur["clicked_known"] else None,
            "reported": cur["reported"] if cur["reported_known"] else None,
            "click_rate_pct": click, "report_rate_pct": report,
            "risk_index_pp": risk_index, "basis": cur["basis"]})

    training = training_tracking(ds, as_of)
    policies = policy_tracking(ds, as_of)
    train_by = {g["group"]: g for g in training.get("by_department", [])}
    policy_by = {g["group"]: g for g in policies.get("by_department", [])}

    departments = []
    for dept in sorted(series):
        pts = [p for p in series[dept] if p["period"]]
        trend = {"available": False,
                 "reason": "needs >=2 dated periods with click and report "
                           "rates"}
        dated_risk = [p for p in pts if p["risk_index_pp"] is not None]
        if len(dated_risk) >= 2:
            delta = round(dated_risk[-1]["risk_index_pp"]
                          - dated_risk[0]["risk_index_pp"], 2)
            trend = {"available": True,
                     "first_period": dated_risk[0]["period"],
                     "last_period": dated_risk[-1]["period"],
                     "risk_index_delta_pp": delta,
                     "direction": ("improving" if delta < -1 else
                                   "worsening" if delta > 1 else "flat"),
                     "click_rate_delta_pp": round(
                         dated_risk[-1]["click_rate_pct"]["value"]
                         - dated_risk[0]["click_rate_pct"]["value"], 2),
                     "report_rate_delta_pp": round(
                         dated_risk[-1]["report_rate_pct"]["value"]
                         - dated_risk[0]["report_rate_pct"]["value"], 2)}
        latest = pts[-1] if pts else series[dept][-1]
        flags = []
        if (latest["click_rate_pct"]["available"]
                and latest["click_rate_pct"]["value"] > click_flag_pct):
            flags.append(f"latest click rate above {click_flag_pct}% "
                         "operator threshold")
        for label, table, threshold in (
                ("training completion", train_by, training_flag_pct),
                ("policy acknowledgment", policy_by, policy_flag_pct)):
            g = table.get(dept)
            if g and g["completion_rate_pct"]["available"] and \
                    g["completion_rate_pct"]["value"] < threshold:
                flags.append(f"{label} below {threshold}% operator threshold")
        departments.append({
            "department": dept, "points": series[dept], "trend": trend,
            "latest_period": latest["period"],
            "training_completion_pct":
                train_by.get(dept, {}).get("completion_rate_pct")
                or unavailable("no training records for department"),
            "policy_acknowledgment_pct":
                policy_by.get(dept, {}).get("completion_rate_pct")
                or unavailable("no policy records for department"),
            "flags": flags})

    return {"available": True, "departments": departments,
            "thresholds": {"click_flag_pct": click_flag_pct,
                           "training_flag_pct": training_flag_pct,
                           "policy_flag_pct": policy_flag_pct},
            "definition": "risk_index_pp = click_rate_pct - report_rate_pct "
                          "(percentage points; lower is better). A "
                          "transparent tracking index, not a predictive "
                          "risk model. Direction: delta < -1pp improving, "
                          "> +1pp worsening, else flat.",
            "note": "Department aggregates only; no individual ranking."}
