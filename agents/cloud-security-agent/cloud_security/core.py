
"""Cloud posture scoring over supplied configuration findings: IAM,
storage, network, logging, encryption, and compute categories scored
from findings Erik supplies. It connects to no cloud account, holds no
credentials, and changes no configuration. Distinct from network-defense
(on-prem/LAN) and identity-access (workforce identity): this is cloud
configuration posture from an exported findings file. Defensive only."""
from __future__ import annotations
from datetime import date
from .common import (UNAVAILABLE, SEVERITY_WEIGHT, boolean, clean_rows,
                     counts, coverage, parse_date, rows_from, severity, text)

CATEGORIES = ("iam", "storage", "network", "logging", "encryption", "compute", "other")
_CAT_KEYWORDS = [
    ("iam", ("iam", "identity", "role", "policy", "mfa", "privilege", "permission", "user", "group")),
    ("storage", ("storage", "bucket", "blob", "object", "database", "snapshot", "volume")),
    ("network", ("network", "firewall", "security group", "ingress", "egress", "vpc", "port", "public ip")),
    ("logging", ("logging", "audit", "trail", "monitor", "alert")),
    ("encryption", ("encryption", "kms", "tls", "certificate", "key rotation")),
    ("compute", ("compute", "instance", "vm", "container", "kubernetes", "function")),
]
OPEN = {"open", "new", "confirmed", "in_progress", "reopened", "fail", "failed"}
CLOSED = {"fixed", "resolved", "closed", "pass", "passed", "accepted_risk", "suppressed"}

def category_of(row):
    raw = (text(row, "category", "domain") or "").lower()
    if raw in CATEGORIES:
        return raw, "supplied"
    hay = " ".join(str(row.get(k, "")) for k in
                   ("category", "service", "resource_type", "title")).lower()
    for cat, words in _CAT_KEYWORDS:
        if any(w in hay for w in words):
            return cat, "inferred_from_keywords"
    return "other", UNAVAILABLE

def combo_flags(row, cat):
    """Dangerous combinations from supplied boolean flags only."""
    flags = []
    public = boolean(row.get("public_exposure", row.get("public")))
    encrypted = boolean(row.get("encrypted", row.get("encryption_enabled")))
    privileged = boolean(row.get("privileged", row.get("admin")))
    mfa = boolean(row.get("mfa_enabled", row.get("mfa")))
    wildcard = boolean(row.get("wildcard_policy", row.get("wildcard")))
    if public and encrypted is False:
        flags.append("public_and_unencrypted")
    if public and cat == "storage":
        flags.append("public_storage")
    if privileged and mfa is False:
        flags.append("privileged_without_mfa")
    if wildcard:
        flags.append("wildcard_policy")
    if public and cat == "network":
        flags.append("public_network_exposure")
    return flags

def analyze(data, as_of=None, synthetic=False):
    as_of = as_of or date.today()
    raw = rows_from(data, ("findings", "results", "data", "records", "checks"))
    rows, refused, invalid = clean_rows(raw)
    fields = {"id": ("id", "finding_id", "check_id"), "title": ("title", "name", "check"),
              "provider": ("provider", "cloud"), "service": ("service",),
              "resource_type": ("resource_type", "resource"), "category": ("category", "domain"),
              "severity": ("severity",), "status": ("status", "state", "result"),
              "public_exposure": ("public_exposure", "public"),
              "encrypted": ("encrypted", "encryption_enabled"),
              "privileged": ("privileged", "admin"), "mfa_enabled": ("mfa_enabled", "mfa"),
              "discovered": ("discovered", "found"), "owner": ("owner",)}
    seen, findings, dupes = set(), [], 0
    for r in rows:
        fid = text(r, "id", "finding_id", "check_id")
        title = text(r, "title", "name", "check")
        resource = text(r, "resource_type", "resource")
        key = (fid or "|".join(x or "" for x in (title, resource))).lower()
        if key.strip("|") and key in seen:
            dupes += 1; continue
        if key.strip("|"):
            seen.add(key)
        sev = severity(r.get("severity"))
        status = (text(r, "status", "state", "result") or "").lower().replace(" ", "_") or None
        cat, cat_basis = category_of(r)
        is_open = status in OPEN if status in OPEN | CLOSED else None
        flags = combo_flags(r, cat) if is_open else []
        discovered = parse_date(r.get("discovered") or r.get("found"))
        findings.append({
            "id": fid or UNAVAILABLE, "title": title or UNAVAILABLE,
            "provider": text(r, "provider", "cloud") or UNAVAILABLE,
            "service": text(r, "service") or UNAVAILABLE,
            "resource_type": resource or UNAVAILABLE,
            "category": cat, "category_basis": cat_basis,
            "severity": sev or UNAVAILABLE,
            "status": status if status in OPEN | CLOSED else UNAVAILABLE,
            "open": is_open if is_open is not None else UNAVAILABLE,
            "combination_flags": flags,
            "owner": text(r, "owner") or UNAVAILABLE,
            "discovered": discovered.isoformat() if discovered else UNAVAILABLE,
            "age_days": (as_of - discovered).days if discovered else UNAVAILABLE,
            "_sev": sev, "_open": is_open,
        })
    # Posture per category: 100 minus severity deductions for open findings,
    # floored at 0. A category with no supplied findings is unavailable --
    # absence of findings is not proof of good posture.
    posture = {}
    for cat in CATEGORIES:
        in_cat = [f for f in findings if f["category"] == cat]
        if not in_cat:
            posture[cat] = {"score": UNAVAILABLE, "basis": "no findings supplied for this category",
                            "open": 0, "closed": 0}
            continue
        deduction = sum(SEVERITY_WEIGHT.get(f["_sev"], 0) for f in in_cat if f["_open"])
        combo = sum(10 for f in in_cat if f["_open"] and f["combination_flags"])
        unknown_sev = sum(1 for f in in_cat if f["_open"] and not f["_sev"])
        posture[cat] = {
            "score": max(0, 100 - deduction - combo),
            "basis": "100 - severity deductions (critical40/high25/medium12/low5/info1) - 10 per open combination-flag finding, floor 0",
            "open": sum(1 for f in in_cat if f["_open"]),
            "closed": sum(1 for f in in_cat if f["_open"] is False),
            "open_unknown_severity": unknown_sev,
            "deduction": deduction + combo,
        }
    scored = [p["score"] for p in posture.values() if p["score"] != UNAVAILABLE]
    open_f = [f for f in findings if f["_open"]]
    queue = sorted(open_f, key=lambda f: -(SEVERITY_WEIGHT.get(f["_sev"], 0)
                                           + 10 * len(f["combination_flags"])))
    for f in findings:
        del f["_sev"], f["_open"]
    return {
        "agent": "cloud-security-agent",
        "data_label": "SYNTHETIC sample data - not Erik's real cloud posture" if synthetic else "supplied data",
        "boundary": "defensive, authorized-target only; supplied findings only, no cloud connection or credentials, no configuration changed; remediation approval-gated",
        "as_of": as_of.isoformat(),
        "coverage": {"rows_supplied": len(raw), "rows_accepted": len(rows),
                     "rows_refused_secret_shaped": refused, "rows_invalid": invalid,
                     "duplicates_skipped": dupes, "fields": coverage(rows, fields)},
        "summary": {
            "findings": len(findings), "open": len(open_f),
            "open_by_severity": counts(f["severity"] for f in open_f),
            "open_by_category": counts(f["category"] for f in open_f),
            "combination_flagged_open": sum(1 for f in open_f if f["combination_flags"]),
            "overall_posture_score": round(sum(scored) / len(scored), 2) if scored else UNAVAILABLE,
            "overall_basis": "mean of scored categories only; unscored categories are unavailable, not 100",
            "categories_scored": len(scored), "categories_unavailable": len(CATEGORIES) - len(scored),
        },
        "posture_by_category": posture,
        "findings": findings,
        "remediation_queue": [{"id": f["id"], "title": f["title"], "category": f["category"],
                               "severity": f["severity"], "combination_flags": f["combination_flags"],
                               "next_action": "approval-gated: owner to change configuration in the cloud console; Erik approves first"}
                              for f in queue],
        "honest_limits": [
            "Scores supplied findings only; it never connects to a cloud account and cannot confirm current configuration.",
            "A category with no supplied findings scores unavailable, not 100 -- no data is not good posture.",
            "Combination flags come from supplied booleans (public/encrypted/privileged/MFA/wildcard); missing flags are not assumed safe or unsafe.",
        ],
    }
