"""Remediation backlog: supplied `fail` results, prioritized.

Priority = severity_weight (critical 4, high 3, medium 2, low 1)
x exposure_factor (internet 1.5, internal 1.0, isolated 0.6,
unknown 1.5 fail-closed + flag). Fails on unknown control IDs have
no catalog severity, so they are unrankable and listed separately --
never assumed low. Guidance text comes from the catalog; applying a
fix is the owner's act in their own change process. This agent
applies no changes.
"""
from __future__ import annotations

from .catalog import BY_ID, SEVERITY_WEIGHT

EXPOSURE_FACTOR = {"internet": 1.5, "internal": 1.0, "isolated": 0.6}


def remediation_backlog(register: list[dict]) -> dict:
    queue, unrankable = [], []
    for r in register:
        if r["result"] != "fail":
            continue
        control = BY_ID.get(r["control_id"])
        item = {
            "host": r["host"],
            "control_id": r["control_id"],
            "title": r["title"],
            "category": r["category"],
            "severity": r["severity"],
            "exposure": r["exposure"],
            "checked_at": (r["checked_at"].isoformat()
                           if r["checked_at"] else None),
            "owner": r["owner"],
            "evidence": r["evidence"],
            "remediation_guidance": (control["remediation"]
                                     if control else None),
            "flags": [],
        }
        if r["severity"] is None:
            item["priority_score"] = None
            item["flags"].append("unknown_control_id_severity_unavailable")
            unrankable.append(item)
            continue
        factor = EXPOSURE_FACTOR.get(r["exposure"])
        if factor is None:
            factor = 1.5
            item["flags"].append("exposure_unknown_fail_closed_as_internet")
        item["priority_score"] = round(
            SEVERITY_WEIGHT[r["severity"]] * factor, 2)
        item["priority_basis"] = (
            f"severity_weight {SEVERITY_WEIGHT[r['severity']]} "
            f"({r['severity']}) x exposure_factor {factor} "
            f"({r['exposure'] or 'unknown, fail-closed'})")
        queue.append(item)
    queue.sort(key=lambda i: (-i["priority_score"], i["host"],
                              i["control_id"]))
    for n, item in enumerate(queue, 1):
        item["rank"] = n
    return {
        "method": "severity_weight x exposure_factor over supplied "
                  "fail results; triage ordering, not risk quantification",
        "backlog_count": len(queue),
        "backlog": queue,
        "unrankable_fails": unrankable,
    }
