"""Approval gate: an engagement cannot move to 'approved' without a
named approver, valid (unexpired) authorization for every target, and a
complete RoE. Fail-closed -- every blocker is named; approval is never
inferred from silence, and an already-'approved' engagement whose
authorization has since expired is flagged as needing re-approval.
"""
from __future__ import annotations

from datetime import date

from .catalog import check_selections
from .engagement import register
from .roe import check_roe
from .timeline import check_timeline


def evaluate_gate(data: dict, as_of: date | None = None,
                  approver_override: str | None = None) -> dict:
    as_of = as_of or date.today()
    eng = data.get("engagement") if isinstance(data.get("engagement"),
                                               dict) else {}
    status = str(eng.get("status") or "draft").strip().lower()
    approver = (approver_override
                or str(eng.get("approver") or "").strip() or None)

    reg = register(data, as_of)
    roe = check_roe(data.get("roe"))
    authorized = {r["target"].lower() for r in reg["targets"]
                  if r["authorized"] and r["target"]}
    known = {r["target"].lower() for r in reg["targets"] if r["target"]}
    selections = check_selections(data.get("technique_selections"),
                                  authorized, known)
    timeline = check_timeline(data.get("timeline"), roe["windows"])

    blockers, warnings = [], []
    if not str(eng.get("name") or "").strip():
        blockers.append("engagement.name missing")
    if not approver:
        blockers.append("no named approver (engagement.approver missing)")
    if reg["targets_total"] == 0:
        blockers.append("no targets in register")
    for row in reg["targets"]:
        for p in row["problems"]:
            blockers.append(f"target {row['target'] or '(unnamed)'}: {p}")
    if reg["duplicate_targets"]:
        blockers.append("duplicate targets in register: "
                        + ", ".join(reg["duplicate_targets"]))
    for p in roe["problems"]:
        blockers.append(f"roe: {p}")
    for row in selections["selections"]:
        for p in row["problems"]:
            blockers.append(
                f"technique selection {row['technique_id'] or '?'}: {p}")
    if selections["selections_total"] == 0:
        warnings.append("no technique selections (no detection tests "
                        "planned)")
    warnings.extend(f"roe: {w}" for w in roe["warnings"])
    if timeline["planned_outside_windows"]:
        blockers.append(
            f"{timeline['planned_outside_windows']} planned timeline "
            "entr(ies) outside authorized RoE windows")

    approvable = not blockers
    verdict = {
        "as_of": as_of.isoformat(),
        "engagement_name": eng.get("name"),
        "current_status": status,
        "approver": approver,
        "approvable": approvable,
        "blockers": blockers,
        "warnings": warnings,
    }
    if status == "approved" and not approvable:
        verdict["reapproval_required"] = True
        verdict["note"] = ("engagement says 'approved' but the gate no "
                           "longer passes (e.g. authorization expired) -- "
                           "treat as NOT approved until re-approved")
    return {"gate": verdict, "register": reg, "roe": roe,
            "technique_selections": selections, "timeline": timeline}
