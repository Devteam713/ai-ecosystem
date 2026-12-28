"""Third-party vendor security risk over supplied records.

Distinct from procurement-vendor (buying/contracts): security risk
tiers from questionnaire, data access, criticality, certification
expiry, assessment currency. Contacts no vendor. Defensive only."""
from __future__ import annotations
from datetime import date, timedelta
from .common import (UNAVAILABLE, clean_rows, counts, coverage, num,
                     parse_date, rows_from, text)
AGENT = "third-party-risk-agent"
NEXT_ACTION = ("approval-gated: Erik approves any vendor outreach, "
               "reassessment, or contract action outside this agent")
TIERS = ["low", "medium", "high", "critical"]
CRIT = {"critical": 3, "high": 2, "medium": 1, "low": 0}
ACCESS = {"restricted": 3, "confidential": 2, "internal": 1, "public": 0}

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
    raw = rows_from(data, ("vendors", "records", "data"))
    rows, refused, invalid = clean_rows(raw)
    rows, dupes = _dedupe(rows, "id", "vendor_id")
    fields = {"id": ("id",), "criticality": ("criticality",),
              "data_access": ("data_access",),
              "questionnaire_score": ("questionnaire_score",),
              "answers_completed": ("answers_completed",),
              "next_assessment_due": ("next_assessment_due",)}
    items = []
    for r in rows:
        crit = (text(r, "criticality") or "").lower()
        access = (text(r, "data_access") or "").lower()
        ac, at = num(r.get("answers_completed")), num(r.get("answers_total"))
        completeness = (round(100 * ac / at, 2)
                        if ac is not None and at else None)
        score = num(r.get("questionnaire_score"))
        inherent = residual = None
        if crit in CRIT and access in ACCESS:
            inherent = TIERS[min(3, round((CRIT[crit] + ACCESS[access]) / 2))]
            bump = 0
            if (score is not None and score < 60) or \
                    (completeness is not None and completeness < 70):
                bump = 1
            residual = TIERS[min(3, TIERS.index(inherent) + bump)]
        due = parse_date(r.get("next_assessment_due"))
        if due is None:
            state = "no_assessment_date_supplied"
        elif due < as_of:
            state = "overdue"
        elif due <= as_of + timedelta(days=30):
            state = "due_soon"
        else:
            state = "current"
        expired = []
        for c in r.get("certifications") or []:
            if isinstance(c, dict):
                exp = parse_date(c.get("expires"))
                if exp and exp < as_of:
                    expired.append(text(c, "name") or "unnamed certification")
        flags = []
        if residual is None:
            flags.append("risk_tier_unavailable_inputs_missing")
        if completeness is not None and completeness < 70:
            flags.append("questionnaire_incomplete")
        if score is not None and score < 60:
            flags.append("questionnaire_score_below_60")
        if expired:
            flags.append("certification_expired_supplied_claim")
        if state in ("overdue", "no_assessment_date_supplied"):
            flags.append(state)
        priority = round((TIERS.index(residual) + 1) * 25 if residual else 40)
        priority += (50 if state == "overdue" else 0) \
            + (30 if expired else 0) \
            + (20 if "questionnaire_incomplete" in flags else 0)
        items.append({
            "id": text(r, "id", "vendor_id") or UNAVAILABLE,
            "name": text(r, "name") or UNAVAILABLE,
            "criticality": crit if crit in CRIT else UNAVAILABLE,
            "data_access": access if access in ACCESS else UNAVAILABLE,
            "questionnaire_completeness_pct": completeness
                if completeness is not None else UNAVAILABLE,
            "questionnaire_score": score if score is not None else UNAVAILABLE,
            "inherent_risk_tier": inherent or UNAVAILABLE,
            "residual_risk_tier": residual or UNAVAILABLE,
            "tier_basis": "mean(criticality, data access); +1 tier if score<60 or completeness<70%",
            "assessment_state": state,
            "expired_certifications": expired,
            "flags": flags, "priority_score": priority})
    summary = {
        "vendors": len(items),
        "residual_risk_tiers": counts(i["residual_risk_tier"] for i in items),
        "assessment_states": counts(i["assessment_state"] for i in items),
        "vendors_with_expired_certifications": sum(
            1 for i in items if i["expired_certifications"]),
    }
    return _finish(synthetic, as_of, raw, rows, refused, invalid, dupes,
                   fields, summary, "vendors", items, _queue(items),
                   "defensive, supplied vendor records only; no vendor "
                   "contacted and no purchase approved by this agent",
                   ["Scores supplied records only; cannot verify answers "
                    "or certification authenticity.",
                    "Tiers are a transparent triage heuristic, not a "
                    "compliance determination."])
