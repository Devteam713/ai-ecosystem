
"""Referral/affiliate register, commissions, payout gate, fraud flags.
Supplied data only. Identity fields are masked in every output.
No payment is ever sent by this code."""
from __future__ import annotations
import hashlib
from collections import defaultdict
from .ingest import get, parse_number, parse_date, coverage

FIELDS = {"referral_id": ("referral_id", "id"),
          "referrer_id": ("referrer_id", "affiliate_id", "partner_id", "referrer"),
          "referee_id": ("referee_id", "referred_id", "customer_id", "referee"),
          "date": ("date", "created_at", "referred_at"),
          "order_amount": ("order_amount", "amount", "revenue", "order_total"),
          "status": ("status",),
          "commission_rate": ("commission_rate", "rate")}
ELIGIBLE = {"approved", "completed", "paid_eligible", "confirmed"}
EXCLUDED = {"pending", "refunded", "cancelled", "canceled", "rejected", "fraud"}

def mask(value):
    """Mask an identity value: first 2 chars + sha256 prefix. Never raw."""
    if value in (None, ""):
        return None
    s = str(value)
    digest = hashlib.sha256(s.encode()).hexdigest()[:8]
    return f"{s[:2]}***#{digest}"

def _rows(ds):
    out = []
    for r in ds["rows"]:
        out.append({
            "referral_id": get(r, *FIELDS["referral_id"]),
            "referrer_id": get(r, *FIELDS["referrer_id"]),
            "referee_id": get(r, *FIELDS["referee_id"]),
            "date": parse_date(get(r, *FIELDS["date"])),
            "order_amount": parse_number(get(r, *FIELDS["order_amount"])),
            "status": str(get(r, "status") or "pending").strip().lower(),
            "commission_rate": parse_number(get(r, *FIELDS["commission_rate"])),
            "referee_email_masked": mask(get(r, "referee_email", "email")),
            "device_masked": mask(get(r, "device_id", "device")),
            "_email_key": mask(get(r, "referee_email", "email")),
            "_device_key": mask(get(r, "device_id", "device")),
        })
    return out

def register(ds):
    rows = _rows(ds)
    partners = {}
    for r in rows:
        p = partners.setdefault(str(r["referrer_id"]), {
            "partner_id": r["referrer_id"], "referrals": 0,
            "by_status": defaultdict(int), "referees": set()})
        p["referrals"] += 1
        p["by_status"][r["status"]] += 1
        if r["referee_id"]:
            p["referees"].add(str(r["referee_id"]))
    partner_list = [{"partner_id": p["partner_id"], "referrals": p["referrals"],
                     "unique_referees": len(p["referees"]),
                     "by_status": dict(p["by_status"])}
                    for p in sorted(partners.values(),
                                    key=lambda x: -x["referrals"])]
    return {"coverage": coverage(ds, FIELDS), "total_referrals": len(rows),
            "partners": partner_list,
            "referrals": [{k: (v.isoformat() if k == "date" and v else v)
                           for k, v in r.items() if not k.startswith("_")}
                          for r in rows],
            "note": "Identity fields (email/device) are masked; raw values "
                    "are never echoed."}

def commissions(ds, default_rate=None, flat=None):
    """Commission per referral: row rate, else --rate, else flat amount.
    Only eligible statuses earn; missing amount/rate -> unavailable."""
    rows = _rows(ds)
    items, by_partner = [], defaultdict(float)
    for r in rows:
        rate = r["commission_rate"] if r["commission_rate"] is not None else default_rate
        entry = {"referral_id": r["referral_id"], "partner_id": r["referrer_id"],
                 "status": r["status"], "order_amount": r["order_amount"],
                 "rate_used": rate}
        if r["status"] in EXCLUDED:
            entry["commission"] = {"value": 0.0, "available": True,
                "reason": f"status {r['status']!r} is not commission-eligible"}
        elif r["status"] not in ELIGIBLE:
            entry["commission"] = {"value": None, "available": False,
                "reason": f"unknown status {r['status']!r}; eligibility "
                          "not assumed"}
        elif flat is not None:
            entry["commission"] = {"value": round(flat, 2), "available": True,
                                   "method": "flat amount per eligible referral"}
        elif rate is None:
            entry["commission"] = {"value": None, "available": False,
                "reason": "no commission_rate on row and no --rate supplied"}
        elif r["order_amount"] is None:
            entry["commission"] = {"value": None, "available": False,
                "reason": "order_amount missing; commission not invented"}
        else:
            entry["commission"] = {"value": round(r["order_amount"] * rate, 2),
                "available": True, "method": "order_amount * rate"}
        if entry["commission"]["available"] and entry["commission"]["value"]:
            by_partner[str(r["referrer_id"])] += entry["commission"]["value"]
        items.append(entry)
    return {"coverage": coverage(ds, FIELDS), "items": items,
            "by_partner": {k: round(v, 2) for k, v in sorted(by_partner.items())},
            "total_commission": round(sum(by_partner.values()), 2),
            "eligible_statuses": sorted(ELIGIBLE),
            "note": "Computed from supplied amounts/rates only."}

def payout_batch(ds, default_rate=None, flat=None, approved_by=None,
                 min_payout=None):
    comm = commissions(ds, default_rate=default_rate, flat=flat)
    approved = bool(approved_by and str(approved_by).strip())
    lines = []
    for partner, amount in comm["by_partner"].items():
        below = min_payout is not None and amount < min_payout
        lines.append({"partner_id": partner, "amount": amount,
                      "status": ("below_minimum_held" if below else
                                 "approved_for_manual_payout" if approved
                                 else "pending_approval")})
    payable = round(sum(l["amount"] for l in lines
                        if l["status"] != "below_minimum_held"), 2)
    return {"lines": lines, "payable_total": payable,
            "min_payout": min_payout,
            "status": ("approved_for_manual_payout" if approved
                       else "pending_approval"),
            "approved_by": approved_by if approved else None,
            "approval_gate": "A named human approver (--approved-by) is "
                             "required. Even then, payment is made manually "
                             "outside this tool.",
            "paid": False,
            "note": "NO PAYMENT SENT. This tool has no payment integration; "
                    "amounts are computed from supplied data only."}

def fraud_flags(ds, velocity_per_day=10):
    """Heuristic flags for human review. Not proof of fraud."""
    rows = _rows(ds)
    flags = []
    # Self-referral
    for r in rows:
        if r["referrer_id"] and r["referee_id"] and \
                str(r["referrer_id"]) == str(r["referee_id"]):
            flags.append({"type": "self_referral",
                          "referral_id": r["referral_id"],
                          "partner_id": r["referrer_id"],
                          "detail": "referrer_id == referee_id"})
    # Velocity: same partner, same day, over threshold
    per_day = defaultdict(list)
    for r in rows:
        if r["referrer_id"] and r["date"]:
            per_day[(str(r["referrer_id"]), r["date"].isoformat())].append(r)
    for (partner, day), group in sorted(per_day.items()):
        if len(group) > velocity_per_day:
            flags.append({"type": "velocity", "partner_id": partner,
                          "date": day, "count": len(group),
                          "threshold": velocity_per_day,
                          "detail": f"{len(group)} referrals in one day "
                                    f"(> {velocity_per_day})"})
    # Duplicate referee across partners
    referee_partners = defaultdict(set)
    for r in rows:
        if r["referee_id"] and r["referrer_id"]:
            referee_partners[str(r["referee_id"])].add(str(r["referrer_id"]))
    for referee, partners in sorted(referee_partners.items()):
        if len(partners) > 1:
            flags.append({"type": "duplicate_referee",
                          "referee_id": referee,
                          "partner_ids": sorted(partners),
                          "detail": "same referee credited to multiple partners"})
    # Shared identity shapes (masked) across distinct referees
    for field, label in (("_email_key", "shared_email"),
                         ("_device_key", "shared_device")):
        groups = defaultdict(set)
        for r in rows:
            if r[field] and r["referee_id"]:
                groups[r[field]].add(str(r["referee_id"]))
        for key, referees in sorted(groups.items()):
            if len(referees) > 1:
                flags.append({"type": label, "identity_masked": key,
                              "referee_count": len(referees),
                              "detail": "same masked identity across "
                                        "multiple referees"})
    return {"coverage": coverage(ds, FIELDS), "flags": flags,
            "flag_count": len(flags),
            "velocity_threshold_per_day": velocity_per_day,
            "note": "Heuristics for human review, not proof of fraud. "
                    "Identity values are masked (prefix + hash)."}
