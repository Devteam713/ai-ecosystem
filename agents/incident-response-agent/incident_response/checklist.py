"""Containment checklist template + runs (defensive actions only).

The template lists containment steps an authorized defender takes on
systems they own/control. This module only RECORDS a run (done / pending /
blocked / na per item); it performs none of the actions itself.
"""
from __future__ import annotations

from .io_utils import InputError, norm_ts, reject_secrets

RESULTS = ("done", "pending", "blocked", "na")

DEFAULT_CONTAINMENT_CHECKLIST = [
    {"id": "preserve-evidence",
     "action": "Preserve evidence first (logs/snapshots hashed into the "
               "evidence register) before changes destroy it"},
    {"id": "isolate-affected",
     "action": "Isolate affected host/account from the network/service "
               "you control, if impact allows"},
    {"id": "revoke-sessions",
     "action": "Revoke active sessions/tokens for affected accounts"},
    {"id": "disable-compromised-accounts",
     "action": "Disable or lock compromised accounts pending reset"},
    {"id": "rotate-exposed-credentials",
     "action": "Rotate exposed credentials via the provider; record only "
               "that rotation happened, never the new value"},
    {"id": "block-known-bad-at-boundary",
     "action": "Block known-bad indicators at your own boundary "
               "(firewall/DNS/mail rules you control)"},
    {"id": "check-backups",
     "action": "Verify clean backups exist before eradication/recovery"},
    {"id": "notify-stakeholders",
     "action": "Notify stakeholders/owner; log it in the comms log"},
    {"id": "scope-check",
     "action": "Check for other affected assets/accounts in your own "
               "environment before declaring containment"},
]


def score_items(items: list[dict]) -> dict:
    counts = {r: 0 for r in RESULTS}
    for item in items:
        result = str(item.get("result", "pending")).lower()
        if result not in RESULTS:
            raise InputError(f"checklist result {result!r} not in {RESULTS}")
        counts[result] += 1
    applicable = len(items) - counts["na"]
    return {
        "items": len(items), **counts,
        "completion_pct": (round(100.0 * counts["done"] / applicable, 2)
                           if applicable else None),
        "completion_basis": (f"{counts['done']}/{applicable} applicable "
                             "items done (na excluded)"
                             if applicable else
                             "unavailable: no applicable items"),
        "blocked_items": [i.get("id") for i in items
                          if str(i.get("result", "")).lower() == "blocked"],
        "pending_items": [i.get("id") for i in items
                          if str(i.get("result", "pending")).lower()
                          == "pending"],
    }


def run_checklist(case: dict, results: dict, actor="", at=None,
                  notes: dict | None = None) -> dict:
    """Record one containment run from the template.

    results maps template item id -> done|pending|blocked|na. Items not
    mentioned are recorded pending (never assumed done).
    """
    known = {i["id"] for i in DEFAULT_CONTAINMENT_CHECKLIST}
    unknown = sorted(set(results) - known)
    if unknown:
        raise InputError(f"unknown checklist item(s) {unknown}; "
                         f"want ids from {sorted(known)}")
    notes = notes or {}
    reject_secrets(*notes.values())
    items = []
    for tmpl in DEFAULT_CONTAINMENT_CHECKLIST:
        result = str(results.get(tmpl["id"], "pending")).lower()
        if result not in RESULTS:
            raise InputError(f"result for {tmpl['id']!r} must be one of "
                             f"{RESULTS}")
        items.append({**tmpl, "result": result,
                      "note": str(notes.get(tmpl["id"], ""))})
    run = {"run_at": norm_ts(at), "actor": str(actor), "items": items,
           "score": score_items(items)}
    case.setdefault("containment_runs", []).append(run)
    return run


def latest_run_summary(case: dict) -> dict:
    runs = case.get("containment_runs") or []
    if not runs:
        return {"available": False,
                "reason": "no containment checklist run recorded",
                "runs": 0}
    latest = runs[-1]
    return {"available": True, "runs": len(runs),
            "latest_run_at": latest.get("run_at"),
            "actor": latest.get("actor", ""), **latest.get("score", {})}
