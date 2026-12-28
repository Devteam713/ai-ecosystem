"""Bug-bounty report triage over supplied records (own programs only).

Distinct from vulnerability-hunter (scanner findings) and
penetration-tester (test execution): inbound report dedupe, scope
fail-closed checks, severity, approval-gated reward recommendation
from a supplied policy. Pays nothing. Defensive, authorized only."""
from __future__ import annotations
from datetime import date
from .common import (UNAVAILABLE, boolean, clean_rows, counts, coverage,
                     num, parse_date, rows_from, severity, text)
AGENT = "bug-bounty-triage-agent"
NEXT_ACTION = ("approval-gated: Erik decides validity, reply, and any "
               "reward outside this agent; nothing is paid or sent here")
SEV_WEIGHT = {"critical": 40, "high": 25, "medium": 12, "low": 5, "info": 1}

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
    raw = rows_from(data, ("reports", "records", "data"))
    rows, refused, invalid = clean_rows(raw)
    rows, dupes = _dedupe(rows, "id", "report_id")
    policy = data.get("reward_policy") if isinstance(data, dict) else None
    policy = policy if isinstance(policy, dict) else {}
    fields = {"id": ("id",), "asset": ("asset",),
              "asset_in_scope": ("asset_in_scope",),
              "severity": ("severity", "cvss"), "status": ("status",),
              "submitted": ("submitted",)}
    seen_keys, items = {}, []
    for r in rows:
        rid = text(r, "id", "report_id") or UNAVAILABLE
        title = text(r, "title") or ""
        asset = text(r, "asset") or ""
        key = (title.lower().strip(), asset.lower().strip())
        duplicate_of = text(r, "duplicate_of")
        is_dup = bool(duplicate_of) or (all(key) and key in seen_keys)
        if all(key) and key not in seen_keys:
            seen_keys[key] = rid
        in_scope = boolean(r.get("asset_in_scope"))
        sev = severity(r.get("severity", r.get("cvss")))
        status = (text(r, "status") or "").lower() or None
        submitted = parse_date(r.get("submitted"))
        age = (as_of - submitted).days if submitted else None
        flags = []
        if is_dup:
            flags.append("duplicate_candidate")
        if in_scope is False:
            flags.append("asset_out_of_scope")
        elif in_scope is None:
            flags.append("scope_unavailable")
        if sev is None:
            flags.append("severity_unavailable")
        if status not in ("closed", "resolved") and age is not None and age > 14:
            flags.append("triage_sla_over_14d")
        band = policy.get(sev) if sev else None
        reward, basis = None, UNAVAILABLE
        if is_dup or in_scope is not True or sev is None:
            basis = "no recommendation: duplicate, scope, or severity gate"
        elif isinstance(band, (list, tuple)) and len(band) == 2 \
                and num(band[0]) is not None and num(band[1]) is not None:
            reward = round((num(band[0]) + num(band[1])) / 2, 2)
            basis = "midpoint of supplied reward_policy band; approval-gated"
        else:
            basis = "no supplied reward_policy band for severity"
        priority = 0 if status in ("closed", "resolved") else round(
            SEV_WEIGHT.get(sev, 8) + (20 if "triage_sla_over_14d" in flags else 0)
            - (30 if is_dup else 0), 2)
        items.append({
            "id": rid, "title": title or UNAVAILABLE,
            "asset": asset or UNAVAILABLE,
            "asset_in_scope": in_scope if in_scope is not None else UNAVAILABLE,
            "severity": sev or UNAVAILABLE,
            "status": status or UNAVAILABLE,
            "age_days": age if age is not None else UNAVAILABLE,
            "duplicate_of": duplicate_of or (seen_keys.get(key)
                                             if is_dup else None) or UNAVAILABLE,
            "reward_recommendation": reward if reward is not None else UNAVAILABLE,
            "reward_basis": basis,
            "flags": flags, "priority_score": max(priority, 0)})
    summary = {
        "reports": len(items),
        "statuses": counts(i["status"] for i in items),
        "severities": counts(i["severity"] for i in items),
        "duplicates_flagged": sum(1 for i in items
                                  if "duplicate_candidate" in i["flags"]),
        "out_of_scope": sum(1 for i in items
                            if "asset_out_of_scope" in i["flags"]),
        "reward_recommendations_total": round(sum(
            i["reward_recommendation"] for i in items
            if isinstance(i["reward_recommendation"], (int, float))), 2),
        "reward_policy_supplied": bool(policy),
    }
    return _finish(synthetic, as_of, raw, rows, refused, invalid, dupes,
                   fields, summary, "reports", items, _queue(items),
                   "defensive, own programs only; supplied reports only; "
                   "no payment, reply, or exploit validation by this agent",
                   ["Triages supplied records only; cannot confirm a "
                    "finding is real or reproducible.",
                    "Reward figures are midpoints of Erik's supplied "
                    "policy bands, approval-gated, never paid here."])
