
"""Security control design/build/validation register over supplied data.

Distinct from hardening-cis (benchmark checks), vulnerability-hunter
(scanner findings), identity-access and network-defense (their domains):
this agent owns the control register itself -- is each control designed,
built, owned, evidenced, and validated on schedule, and where are the gaps?
It designs nothing into production and validates nothing live; it scores
the register Erik supplies. Defensive, authorized-target only."""
from __future__ import annotations
from datetime import date, timedelta
from .common import (UNAVAILABLE, clean_rows, counts, coverage, num, pct,
                     rows_from, text, parse_date)

FAMILIES = {"preventive", "detective", "corrective", "deterrent", "compensating"}
STATUSES = {"not_started", "designed", "implemented", "validated", "failed", "retired"}
CRITICALITY = {"critical": 4, "high": 3, "medium": 2, "low": 1}
# Design-completeness points (total 100), basis shown per control.
DESIGN_POINTS = {"owner": 15, "family": 10, "domain": 10, "evidence": 20,
                 "validation_due": 15, "effectiveness": 15, "coverage_pct": 15}
DUE_SOON_DAYS = 30

def _effectiveness(row):
    v = row.get("effectiveness")
    if isinstance(v, str) and v.strip().lower() in ("high", "medium", "low"):
        return {"high": 85.0, "medium": 60.0, "low": 30.0}[v.strip().lower()], "word_mapped"
    p = pct(v)
    return (p, "supplied") if p is not None else (None, UNAVAILABLE)

def _validation_state(status, due, last, as_of):
    if status == "retired":
        return "retired"
    if status == "failed":
        return "failed_validation"
    if due is None:
        return "no_validation_date_supplied"
    if due < as_of:
        return "overdue"
    if due <= as_of + timedelta(days=DUE_SOON_DAYS):
        return "due_soon"
    if status == "validated" and last is not None:
        return "validated_current"
    return "scheduled"

def analyze(data, as_of=None, synthetic=False):
    as_of = as_of or date.today()
    raw = rows_from(data, ("controls", "register", "results", "data", "records"))
    rows, refused, invalid = clean_rows(raw)
    fields = {"id": ("id", "control_id"), "title": ("title", "name"),
              "family": ("family", "type"), "domain": ("domain", "category"),
              "owner": ("owner",), "status": ("status", "state"),
              "effectiveness": ("effectiveness",), "coverage_pct": ("coverage_pct", "coverage"),
              "last_validated": ("last_validated",), "validation_due": ("validation_due", "due"),
              "evidence": ("evidence", "evidence_ref"),
              "asset_criticality": ("asset_criticality", "criticality")}
    seen, controls, dupes = set(), [], 0
    for r in rows:
        cid = text(r, "id", "control_id")
        title = text(r, "title", "name")
        key = (cid or title or "").lower()
        if key and key in seen:
            dupes += 1
            continue
        if key:
            seen.add(key)
        family = (text(r, "family", "type") or "").lower() or None
        status = (text(r, "status", "state") or "").lower().replace(" ", "_") or None
        eff, eff_basis = _effectiveness(r)
        cov = pct(r.get("coverage_pct", r.get("coverage")))
        due = parse_date(r.get("validation_due") or r.get("due"))
        last = parse_date(r.get("last_validated"))
        crit = (text(r, "asset_criticality", "criticality") or "").lower() or None
        present = {"owner": bool(text(r, "owner")), "family": family in FAMILIES,
                   "domain": bool(text(r, "domain", "category")),
                   "evidence": bool(text(r, "evidence", "evidence_ref")),
                   "validation_due": due is not None,
                   "effectiveness": eff is not None, "coverage_pct": cov is not None}
        design_score = sum(DESIGN_POINTS[k] for k, ok in present.items() if ok)
        gaps = [k for k, ok in present.items() if not ok]
        if family and family not in FAMILIES:
            gaps.append("family_unrecognized")
        if status and status not in STATUSES:
            gaps.append("status_unrecognized")
        state = _validation_state(status if status in STATUSES else None, due, last, as_of)
        # Priority: criticality x residual weakness + overdue/failed pressure.
        # Unknown effectiveness is penalized as unknown, never assumed strong.
        weakness = (100 - eff) if eff is not None else 70
        if cov is not None:
            weakness = round((weakness + (100 - cov)) / 2, 2)
        priority = round(CRITICALITY.get(crit, 2) * weakness
                         + (100 if state == "overdue" else 0)
                         + (150 if state == "failed_validation" else 0)
                         + (40 if state == "no_validation_date_supplied" else 0), 2)
        controls.append({
            "id": cid or UNAVAILABLE, "title": title or UNAVAILABLE,
            "family": family if family in FAMILIES else UNAVAILABLE,
            "domain": text(r, "domain", "category") or UNAVAILABLE,
            "owner": text(r, "owner") or UNAVAILABLE,
            "status": status if status in STATUSES else UNAVAILABLE,
            "effectiveness": eff if eff is not None else UNAVAILABLE,
            "effectiveness_basis": eff_basis,
            "coverage_pct": cov if cov is not None else UNAVAILABLE,
            "asset_criticality": crit if crit in CRITICALITY else UNAVAILABLE,
            "last_validated": last.isoformat() if last else UNAVAILABLE,
            "validation_due": due.isoformat() if due else UNAVAILABLE,
            "validation_state": state,
            "design_completeness_score": design_score,
            "design_gaps": gaps,
            "priority_score": priority,
            "priority_basis": "criticality_weight x residual weakness (effectiveness/coverage; unknown effectiveness=70) + overdue 100 / failed 150 / no-date 40",
        })
    active = [c for c in controls if c["validation_state"] != "retired"]
    validated = [c for c in active if c["validation_state"] == "validated_current"]
    queue = sorted([c for c in active if c["validation_state"] in
                    ("failed_validation", "overdue", "no_validation_date_supplied", "due_soon")
                    or c["design_gaps"]],
                   key=lambda c: -c["priority_score"])
    by_domain = {}
    for c in active:
        d = by_domain.setdefault(c["domain"], {"controls": 0, "validated_current": 0, "overdue_or_failed": 0})
        d["controls"] += 1
        d["validated_current"] += c["validation_state"] == "validated_current"
        d["overdue_or_failed"] += c["validation_state"] in ("overdue", "failed_validation")
    return {
        "agent": "security-engineer-agent",
        "data_label": "SYNTHETIC sample data - not Erik's real register" if synthetic else "supplied data",
        "boundary": "defensive, authorized-target only; supplied register only; recommendations approval-gated, nothing implemented or validated live by this agent",
        "as_of": as_of.isoformat(),
        "coverage": {"rows_supplied": len(raw), "rows_accepted": len(rows),
                     "rows_refused_secret_shaped": refused, "rows_invalid": invalid,
                     "duplicates_skipped": dupes, "fields": coverage(rows, fields)},
        "summary": {
            "controls": len(controls), "active_controls": len(active),
            "validation_states": counts(c["validation_state"] for c in controls),
            "families": counts(c["family"] for c in controls),
            "statuses": counts(c["status"] for c in controls),
            "validated_current_pct": round(100 * len(validated) / len(active), 2) if active else UNAVAILABLE,
            "mean_design_completeness": round(sum(c["design_completeness_score"] for c in active) / len(active), 2) if active else UNAVAILABLE,
            "controls_with_design_gaps": sum(1 for c in active if c["design_gaps"]),
            "by_domain": by_domain,
        },
        "controls": controls,
        "priority_queue": [{"id": c["id"], "title": c["title"], "validation_state": c["validation_state"],
                            "design_gaps": c["design_gaps"], "priority_score": c["priority_score"],
                            "next_action": "approval-gated: owner to remediate design/validation gap; Erik approves any production change"}
                           for c in queue],
        "honest_limits": [
            "Scores the supplied register only; it cannot confirm a control exists, works, or covers what the register claims.",
            "Effectiveness/coverage are supplied values (words mapped high=85/medium=60/low=30, labeled); unknown effectiveness is penalized, never assumed strong.",
            "No control is designed into production, implemented, or live-validated by this agent.",
        ],
    }
