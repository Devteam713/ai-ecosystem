
"""Cohorts, churn-risk flags and lifecycle segments from supplied activity.
Rows: customer_id, date, optional amount/event. Rules are stated in output;
nothing here is a predictive model."""
from __future__ import annotations
from collections import defaultdict
from .ingest import get, parse_number, parse_date, coverage

FIELDS = {"customer_id": ("customer_id", "user_id", "client_id", "account_id", "email"),
          "date": ("date", "activity_date", "order_date", "created_at", "timestamp"),
          "amount": ("amount", "revenue", "total", "order_total")}

def customers(ds):
    """Per-customer summary. Rows lacking id/date are counted, not invented."""
    per, skipped = {}, 0
    for r in ds["rows"]:
        cid = get(r, *FIELDS["customer_id"])
        d = parse_date(get(r, *FIELDS["date"]))
        if not cid or d is None:
            skipped += 1; continue
        c = per.setdefault(str(cid), {"customer_id": str(cid), "dates": [],
                                      "revenue": 0.0, "has_amount": False})
        c["dates"].append(d)
        amt = parse_number(get(r, *FIELDS["amount"]))
        if amt is not None:
            c["revenue"] += amt; c["has_amount"] = True
    for c in per.values():
        c["dates"].sort()
        c["first_seen"] = c["dates"][0]; c["last_seen"] = c["dates"][-1]
        c["activity_count"] = len(c["dates"])
    return per, skipped

def _as_of(per, as_of):
    if as_of:
        d = parse_date(as_of)
        if d is None:
            raise ValueError(f"bad --as-of date: {as_of!r} (use YYYY-MM-DD)")
        return d, "supplied --as-of"
    if not per:
        return None, "unavailable: no usable customer rows"
    return max(c["last_seen"] for c in per.values()), \
        "max activity date in supplied data (default)"

def cohort_retention(ds):
    per, skipped = customers(ds)
    if not per:
        return {"coverage": coverage(ds, FIELDS), "available": False,
                "reason": "no rows with both customer_id and a parseable date",
                "skipped_rows": skipped}
    cohorts = defaultdict(list)
    for c in per.values():
        cohorts[c["first_seen"].strftime("%Y-%m")].append(c)
    table = []
    for month in sorted(cohorts):
        members = cohorts[month]
        y, m = int(month[:4]), int(month[5:7])
        max_offset = 0
        active = defaultdict(set)
        for c in members:
            for d in c["dates"]:
                offset = (d.year - y) * 12 + (d.month - m)
                if offset >= 0:
                    active[offset].add(c["customer_id"])
                    max_offset = max(max_offset, offset)
        periods = [{"month_offset": k,
                    "active_customers": len(active.get(k, set())),
                    "retention_pct": round(len(active.get(k, set()))
                                           / len(members) * 100, 1)}
                   for k in range(max_offset + 1)]
        table.append({"cohort": month, "customers": len(members),
                      "periods": periods})
    return {"coverage": coverage(ds, FIELDS), "available": True,
            "skipped_rows": skipped, "cohorts": table,
            "method": "cohort = first-seen month in supplied data; retention "
                      "= share active in cohort month + offset. First-seen "
                      "left-censors customers acquired before the window."}

# Default rule thresholds (days), stated in every output, CLI-overridable.
DEFAULTS = {"at_risk_days": 60, "dormant_days": 90, "new_days": 30,
            "loyal_min_activity": 5}

def segment_of(c, as_of, cfg):
    recency = (as_of - c["last_seen"]).days
    age = (as_of - c["first_seen"]).days
    if recency > cfg["dormant_days"]:
        return "dormant"
    if recency > cfg["at_risk_days"]:
        return "at_risk"
    if age <= cfg["new_days"]:
        return "new"
    if c["activity_count"] >= cfg["loyal_min_activity"]:
        return "loyal"
    return "active"

def lifecycle(ds, as_of=None, cfg=None):
    cfg = {**DEFAULTS, **(cfg or {})}
    per, skipped = customers(ds)
    asof, basis = _as_of(per, as_of)
    if asof is None:
        return {"coverage": coverage(ds, FIELDS), "available": False,
                "reason": basis, "skipped_rows": skipped}
    segments = defaultdict(list)
    for c in per.values():
        seg = segment_of(c, asof, cfg)
        segments[seg].append({
            "customer_id": c["customer_id"],
            "first_seen": c["first_seen"].isoformat(),
            "last_seen": c["last_seen"].isoformat(),
            "recency_days": (asof - c["last_seen"]).days,
            "activity_count": c["activity_count"],
            "revenue": (round(c["revenue"], 2) if c["has_amount"] else None)})
    order = ["new", "active", "loyal", "at_risk", "dormant"]
    return {"coverage": coverage(ds, FIELDS), "available": True,
            "as_of": asof.isoformat(), "as_of_basis": basis,
            "thresholds": cfg, "skipped_rows": skipped,
            "total_customers": len(per),
            "segments": {s: {"count": len(segments.get(s, [])),
                             "share_pct": round(len(segments.get(s, []))
                                                / len(per) * 100, 1),
                             "customers": sorted(segments.get(s, []),
                                                 key=lambda x: x["customer_id"])}
                         for s in order},
            "rules": "dormant: recency>dormant_days; at_risk: recency>"
                     "at_risk_days; new: first seen within new_days and not "
                     "at-risk/dormant; loyal: activity>=loyal_min_activity "
                     "and recent; else active. Rules, not predictions."}

def churn_risk(ds, as_of=None, cfg=None):
    """Recency/frequency flags only. No probability is claimed."""
    life = lifecycle(ds, as_of=as_of, cfg=cfg)
    if not life.get("available"):
        return life
    flagged = []
    for seg, level in (("dormant", "high"), ("at_risk", "medium")):
        for c in life["segments"][seg]["customers"]:
            reasons = [f"no activity for {c['recency_days']} days "
                       f"(as of {life['as_of']})"]
            if c["activity_count"] >= 3:
                reasons.append(f"previously active ({c['activity_count']} "
                               "activities): lapse is a change, not a one-off")
            elif c["activity_count"] == 1:
                reasons.append("only 1 recorded activity: may never have engaged")
            flagged.append({**c, "segment": seg, "risk_level": level,
                            "reasons": reasons})
    flagged.sort(key=lambda c: -c["recency_days"])
    return {"coverage": life["coverage"], "available": True,
            "as_of": life["as_of"], "as_of_basis": life["as_of_basis"],
            "thresholds": life["thresholds"],
            "total_customers": life["total_customers"],
            "flagged_count": len(flagged), "flagged": flagged,
            "method": "recency/frequency rules on supplied dates; "
                      "no churn probability is estimated"}
