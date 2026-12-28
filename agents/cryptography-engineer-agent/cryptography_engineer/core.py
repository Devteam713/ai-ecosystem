"""Cryptographic lifecycle inventory over supplied metadata.

Distinct from the Crypto Algorithms Team (primitives/math): operational
algorithm/key-size weakness flags, expiry/rotation states, rotation
queue. Metadata only; never keys, seeds, or signing. Defensive only."""
from __future__ import annotations
from datetime import date, timedelta
from .common import (UNAVAILABLE, clean_rows, counts, coverage, num,
                     parse_date, rows_from, text)
AGENT = "cryptography-engineer-agent"
NEXT_ACTION = ("approval-gated: Erik approves and executes any rotation "
               "or migration in his own systems, outside this agent")
WEAK = {"md5", "sha1", "des", "3des", "rc4"}
CRITICALITY = {"critical": 4, "high": 3, "medium": 2, "low": 1}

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

def _weakness(algo, bits):
    a = (algo or "").lower()
    reasons = []
    if a in WEAK or any(a.startswith(w + "-") or a.startswith(w + "_")
                        for w in WEAK):
        reasons.append("weak_algorithm_" + a)
    if "ecb" in a:
        reasons.append("ecb_mode")
    if a.startswith("rsa") and bits is not None and bits < 2048:
        reasons.append("rsa_under_2048_bits")
    if (a.startswith("ec") or a.startswith("ecdsa")) \
            and bits is not None and bits < 224:
        reasons.append("ec_under_224_bits")
    return reasons

def analyze(data, as_of=None, synthetic=False):
    as_of = as_of or date.today()
    raw = rows_from(data, ("crypto_assets", "assets", "records", "data"))
    rows, refused, invalid = clean_rows(raw)
    rows, dupes = _dedupe(rows, "id", "asset_id")
    fields = {"id": ("id",), "algorithm": ("algorithm",),
              "key_size_bits": ("key_size_bits",), "owner": ("owner",),
              "purpose": ("purpose",), "rotation_due": ("rotation_due",)}
    items = []
    for r in rows:
        algo = text(r, "algorithm")
        bits = num(r.get("key_size_bits"))
        due = parse_date(r.get("rotation_due") or r.get("key_expires"))
        if due is None:
            state = "no_rotation_date_supplied"
        elif due < as_of:
            state = "expired"
        elif due <= as_of + timedelta(days=30):
            state = "rotation_due_soon"
        else:
            state = "current"
        weak = _weakness(algo, bits)
        gaps = [k for k, ok in {
            "owner": bool(text(r, "owner")),
            "purpose": bool(text(r, "purpose")),
            "algorithm": bool(algo),
            "rotation_due": due is not None}.items() if not ok]
        crit = (text(r, "criticality") or "").lower()
        flags = list(weak)
        if state in ("expired", "rotation_due_soon",
                     "no_rotation_date_supplied"):
            flags.append(state)
        if gaps:
            flags.append("inventory_incomplete")
        priority = round((100 if state == "expired" else 0)
                         + (60 if weak else 0)
                         + (40 if state == "rotation_due_soon" else 0)
                         + CRITICALITY.get(crit, 2) * 10
                         + len(gaps) * 5, 2)
        if state == "current" and not weak and not gaps:
            priority = 0
        items.append({
            "id": text(r, "id", "asset_id") or UNAVAILABLE,
            "system": text(r, "system", "name") or UNAVAILABLE,
            "algorithm": algo or UNAVAILABLE,
            "key_size_bits": bits if bits is not None else UNAVAILABLE,
            "purpose": text(r, "purpose") or UNAVAILABLE,
            "owner": text(r, "owner") or UNAVAILABLE,
            "key_reference_label": text(r, "key_reference") or UNAVAILABLE,
            "rotation_state": state,
            "rotation_due": due.isoformat() if due else UNAVAILABLE,
            "weakness_flags": weak,
            "inventory_gaps": gaps,
            "flags": flags, "priority_score": priority})
    summary = {
        "crypto_assets": len(items),
        "rotation_states": counts(i["rotation_state"] for i in items),
        "weak_algorithm_assets": sum(1 for i in items if i["weakness_flags"]),
        "expired": sum(1 for i in items if i["rotation_state"] == "expired"),
    }
    return _finish(synthetic, as_of, raw, rows, refused, invalid, dupes,
                   fields, summary, "crypto_assets", items, _queue(items),
                   "defensive, inventory metadata only; never keys, "
                   "seeds, signing, or rotation by this agent",
                   ["Metadata only; cannot confirm algorithms in use, "
                    "implementation quality, or rotation completion.",
                    "Weakness flags are migration heuristics, not "
                    "cryptanalysis or certification."])
