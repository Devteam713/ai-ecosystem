"""Policy register / renewals / coverage gaps / claims over user-supplied
JSON. Policy: {type, provider, premium, premium_frequency
(monthly|quarterly|annual), renewal_date, coverage_limit, deductible}.
Missing premium/renewal -> excluded and named, never invented."""
from __future__ import annotations
import json
from datetime import date
from pathlib import Path

FREQ = {"monthly": 12, "quarterly": 4, "annual": 1, "yearly": 1}

def load_json(path):
    p = Path(path)
    if not p.exists(): raise ValueError(f"file not found: {path}")
    return json.loads(p.read_text(encoding="utf-8"))

def annual_premium(policy):
    prem, freq = policy.get("premium"), str(policy.get("premium_frequency") or "annual").lower()
    if prem is None: return None
    if freq not in FREQ: raise ValueError(f"premium_frequency must be one of {sorted(FREQ)}")
    return float(prem) * FREQ[freq]

def register_summary(policies) -> dict:
    rows, missing_premium, total = [], [], 0.0
    for pol in policies:
        ann = annual_premium(pol)
        if ann is None: missing_premium.append(pol.get("type", "unnamed"))
        else: total += ann
        rows.append({"type": pol.get("type"), "provider": pol.get("provider"),
                     "premium": pol.get("premium"),
                     "premium_frequency": pol.get("premium_frequency", "annual"),
                     "annual_premium": round(ann, 2) if ann is not None else None,
                     "renewal_date": pol.get("renewal_date"),
                     "coverage_limit": pol.get("coverage_limit"),
                     "deductible": pol.get("deductible")})
    return {"policy_count": len(policies), "policies": rows,
            "annual_premium_total": round(total, 2),
            "premium_total_covers": f"{len(policies)-len(missing_premium)} of {len(policies)} policies",
            "missing_premium_types": missing_premium,
            "note": "total excludes policies with no premium supplied; nothing estimated"}

def renewal_alerts(policies, as_of=None, within_days=60) -> dict:
    ref = date.fromisoformat(as_of) if as_of else date.today()
    alerts, no_date = [], []
    for pol in policies:
        if not pol.get("renewal_date"):
            no_date.append(pol.get("type", "unnamed")); continue
        d = date.fromisoformat(pol["renewal_date"])
        days = (d - ref).days
        alerts.append({"type": pol.get("type"), "provider": pol.get("provider"),
                       "renewal_date": pol["renewal_date"], "days_until": days,
                       "overdue": days < 0, "within_window": days <= within_days})
    alerts.sort(key=lambda x: x["days_until"])
    return {"as_of": ref.isoformat(), "within_days": within_days,
            "alerts": [a for a in alerts if a["within_window"]],
            "all_renewals_sorted": alerts,
            "missing_renewal_date_types": no_date}

def coverage_gaps(policies, checklist) -> dict:
    """checklist: user's own category list. Present/missing is a register
    match only - not a judgement that coverage is needed or adequate."""
    have = {}
    for pol in policies:
        t = str(pol.get("type") or "").strip().lower()
        if t: have.setdefault(t, []).append(pol.get("provider"))
    present = [c for c in checklist if c.strip().lower() in have]
    missing = [c for c in checklist if c.strip().lower() not in have]
    extra = sorted(t for t in have if t not in {c.strip().lower() for c in checklist})
    dupes = sorted(t for t, v in have.items() if len(v) > 1)
    return {"checklist": checklist, "present": present, "missing": missing,
            "in_register_not_on_checklist": extra, "duplicate_types": dupes,
            "note": "register match only; not advice on needed/adequate coverage"}

def claim_summary(claims, as_of=None) -> dict:
    ref = date.fromisoformat(as_of) if as_of else date.today()
    rows, by_status = [], {}
    claimed = paid = 0.0; n_claimed = n_paid = 0
    for c in claims:
        opened = date.fromisoformat(c["opened_date"]) if c.get("opened_date") else None
        closed = date.fromisoformat(c["closed_date"]) if c.get("closed_date") else None
        end = closed or ref
        status = str(c.get("status") or "unknown").lower()
        by_status[status] = by_status.get(status, 0) + 1
        if c.get("amount_claimed") is not None:
            claimed += float(c["amount_claimed"]); n_claimed += 1
        if c.get("amount_paid") is not None:
            paid += float(c["amount_paid"]); n_paid += 1
        rows.append({"id": c.get("id"), "type": c.get("type"), "status": status,
                     "amount_claimed": c.get("amount_claimed"),
                     "amount_paid": c.get("amount_paid"),
                     "opened_date": c.get("opened_date"),
                     "closed_date": c.get("closed_date"),
                     "days_open": (end - opened).days if opened else None})
    return {"as_of": ref.isoformat(), "claim_count": len(claims),
            "by_status": by_status, "claims": rows,
            "total_claimed": round(claimed, 2), "total_claimed_covers": f"{n_claimed} of {len(claims)}",
            "total_paid": round(paid, 2), "total_paid_covers": f"{n_paid} of {len(claims)}",
            "paid_pct_of_claimed": round(paid/claimed*100, 1) if claimed else None}
