"""Defensive audits over supplied account references: MFA coverage,
privileged review cycles, dormancy, orphaned/shared flags. Missing input
field -> available:false with reason, never invented. Flags are prompts
for an authorized owner to verify, not proof of compromise."""
from __future__ import annotations

from collections import Counter, defaultdict
from datetime import date, timedelta

from .ingest import account_ref

DEPARTED = {"departed", "terminated", "left", "former", "inactive-owner",
            "offboarded", "separated"}
GENERIC_NAMES = {"admin", "administrator", "root", "shared", "service",
                 "support", "info", "test", "guest", "default", "user"}


def _unavailable(reason):
    return {"available": False, "reason": reason}


def _is_active(rec):
    s = (rec.get("status") or "").strip().lower()
    return s not in {"disabled", "inactive", "suspended", "deleted",
                     "deprovisioned", "false", "off"}


def _pct(part, whole):
    return round(100.0 * part / whole, 2) if whole else None


def mfa_coverage(ds) -> dict:
    if "mfa_enabled" not in ds.mapped:
        return _unavailable("no mfa_enabled field in supplied data; "
                            "MFA coverage unavailable, not assumed")
    active = [r for r in ds.records if _is_active(r)]
    known = [r for r in active if r.get("mfa_enabled") is not None]
    enabled = [r for r in known if r["mfa_enabled"]]
    gaps = [r for r in known if not r["mfa_enabled"]]
    gaps.sort(key=lambda r: (not r.get("privileged"), account_ref(r)))

    def bucket(rows):
        k = [r for r in rows if r.get("mfa_enabled") is not None]
        e = sum(1 for r in k if r["mfa_enabled"])
        return {"accounts": len(rows), "known": len(k), "enabled": e,
                "disabled": len(k) - e, "unknown": len(rows) - len(k),
                "coverage_pct_of_known": _pct(e, len(k))}

    by_system = {}
    if "system" in ds.mapped:
        groups = defaultdict(list)
        for r in active:
            groups[r.get("system") or "(unspecified)"].append(r)
        by_system = {k: bucket(v) for k, v in sorted(groups.items())}
    priv = [r for r in active if r.get("privileged")]
    return {
        "available": True,
        "basis": "active accounts; coverage over accounts whose MFA state "
                 "is known (unknown excluded, counted separately)",
        "overall": bucket(active),
        "privileged": bucket(priv) if "privileged" in ds.mapped
                      else _unavailable("no privileged field supplied"),
        "non_privileged": bucket([r for r in active
                                  if not r.get("privileged")])
                          if "privileged" in ds.mapped else None,
        "by_system": by_system or _unavailable("no system field supplied"),
        "mfa_method_counts": dict(Counter(
            r["mfa_method"] for r in enabled if r.get("mfa_method")))
            if "mfa_method" in ds.mapped else None,
        "gaps_without_mfa": [{
            "account": account_ref(r), "system": r.get("system"),
            "owner": r.get("owner"),
            "privileged": bool(r.get("privileged")),
        } for r in gaps],
        "unknown_mfa_state": [account_ref(r) for r in active
                              if r.get("mfa_enabled") is None],
    }


def dormant_accounts(ds, as_of: date, threshold_days: int = 90) -> dict:
    if "last_login" not in ds.mapped:
        return _unavailable("no last_login field in supplied data; "
                            "dormancy unavailable, not assumed")
    if threshold_days < 1:
        raise ValueError("dormant threshold must be >= 1 day")
    active = [r for r in ds.records if _is_active(r)]
    dormant, never, future, unparseable = [], [], [], []
    for r in active:
        ll = r.get("last_login")
        if ll is None:
            (unparseable if r.get("last_login_present") else never).append(r)
            continue
        age = (as_of - ll).days
        if age < 0:
            future.append({"account": account_ref(r),
                           "last_login": ll.isoformat(),
                           "note": "future-dated; data-quality flag"})
        elif age >= threshold_days:
            dormant.append({
                "account": account_ref(r), "system": r.get("system"),
                "owner": r.get("owner"),
                "privileged": bool(r.get("privileged")),
                "last_login": ll.isoformat(), "age_days": age,
                "bucket": ("365+" if age >= 365 else
                           "180-364" if age >= 180 else "90-179"
                           if threshold_days <= 90 else
                           f"{threshold_days}+"),
            })
    dormant.sort(key=lambda d: -d["age_days"])
    return {
        "available": True, "as_of": as_of.isoformat(),
        "threshold_days": threshold_days,
        "basis": "active accounts; age = as_of - last_login",
        "active_accounts": len(active),
        "dormant_count": len(dormant),
        "dormant_privileged_count": sum(d["privileged"] for d in dormant),
        "buckets": dict(Counter(d["bucket"] for d in dormant)),
        "dormant": dormant,
        "never_logged_in": [account_ref(r) for r in never],
        "never_logged_in_note": "blank last_login in supplied data; verify "
                                "provisioning/use before acting",
        "unparseable_last_login": [account_ref(r) for r in unparseable],
        "future_dated": future,
    }


def privileged_review(ds, as_of: date, interval_days: int = 90) -> dict:
    if "privileged" not in ds.mapped:
        return _unavailable("no privileged field supplied; privileged "
                            "review cycle unavailable")
    if interval_days < 1:
        raise ValueError("review interval must be >= 1 day")
    priv = [r for r in ds.records if r.get("privileged") and _is_active(r)]
    base = {"available": True, "as_of": as_of.isoformat(),
            "interval_days": interval_days,
            "privileged_active_accounts": len(priv),
            "privileged_accounts": [account_ref(r) for r in priv]}
    if "last_review" not in ds.mapped:
        return {**base, "review_cycle": _unavailable(
            "no last_review field supplied; due/overdue unavailable, "
            "not assumed never-reviewed")}
    overdue, due_soon, current, never = [], [], [], []
    for r in priv:
        lr = r.get("last_review")
        if lr is None:
            never.append(account_ref(r))
            continue
        due = lr + timedelta(days=interval_days)
        item = {"account": account_ref(r), "system": r.get("system"),
                "owner": r.get("owner"), "reviewer": r.get("reviewer"),
                "last_review": lr.isoformat(), "next_due": due.isoformat(),
                "days_until_due": (due - as_of).days}
        (overdue if due < as_of else
         due_soon if (due - as_of).days <= 30 else current).append(item)
    overdue.sort(key=lambda i: i["days_until_due"])
    return {**base, "review_cycle": {
        "available": True, "overdue": overdue, "due_within_30d": due_soon,
        "current_count": len(current), "never_reviewed": never,
        "overdue_count": len(overdue), "never_reviewed_count": len(never),
    }}


def orphaned_shared(ds) -> dict:
    orphaned, shared, possible = [], [], []
    owner_known = "owner" in ds.mapped
    for r in ds.records:
        if not _is_active(r):
            continue
        ref = account_ref(r)
        reasons = []
        if owner_known and not (r.get("owner") or "").strip():
            reasons.append("no owner recorded")
        if (r.get("owner_status") or "").strip().lower() in DEPARTED:
            reasons.append(f"owner_status={r['owner_status']}")
        if (r.get("owner") or "").strip().lower() in {
                "unknown", "none", "n/a", "unassigned", "orphaned"}:
            reasons.append("owner recorded as unknown/unassigned")
        if reasons:
            orphaned.append({"account": ref, "system": r.get("system"),
                             "privileged": bool(r.get("privileged")),
                             "reasons": reasons})
        s_reasons = []
        if r.get("shared"):
            s_reasons.append("shared flag set in supplied data")
        if (r.get("account_type") or "").strip().lower() in {
                "shared", "shared-account", "group", "team"}:
            s_reasons.append(f"account_type={r['account_type']}")
        if s_reasons:
            shared.append({"account": ref, "system": r.get("system"),
                           "owner": r.get("owner"),
                           "privileged": bool(r.get("privileged")),
                           "reasons": s_reasons})
        uname = (r.get("username") or "").split("@")[0].strip().lower()
        if uname in GENERIC_NAMES and not s_reasons:
            possible.append({"account": ref, "username": r.get("username"),
                             "note": "generic username; possible shared/"
                                     "default account - verify, not proof"})
    return {
        "available": True,
        "owner_field_supplied": owner_known,
        "orphaned": orphaned,
        "orphaned_note": (None if owner_known else
                          "no owner field supplied; orphan check limited "
                          "to owner_status/owner markers present"),
        "shared": shared,
        "possible_shared_generic_name": possible,
        "counts": {"orphaned": len(orphaned), "shared": len(shared),
                   "possible_shared": len(possible)},
    }


def register_summary(ds) -> dict:
    active = [r for r in ds.records if _is_active(r)]
    return {
        "accounts_total": len(ds.records),
        "accounts_active": len(active),
        "accounts_inactive": len(ds.records) - len(active),
        "by_system": dict(Counter(r.get("system") or "(unspecified)"
                                  for r in active))
                     if "system" in ds.mapped else None,
        "by_account_type": dict(Counter(
            r.get("account_type") or "(unspecified)" for r in active))
            if "account_type" in ds.mapped else None,
        "privileged_active": (sum(1 for r in active if r.get("privileged"))
                              if "privileged" in ds.mapped else None),
        "duplicate_account_refs": sorted(
            ref for ref, n in Counter(account_ref(r) + "|" +
                                      str(r.get("system"))
                                      for r in ds.records).items() if n > 1),
    }
