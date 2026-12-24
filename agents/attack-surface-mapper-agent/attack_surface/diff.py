"""Diff between two supplied snapshots (old -> new).

Keyed by (asset, record_type). Reports added, removed, and changed
records with per-field old/new values; exposure flips to internet-facing
and new CNAME targets are called out. Comparison of supplied files only.
"""
from __future__ import annotations

_FIELDS = ("target", "service", "owner", "internet_facing", "port",
           "protocol", "cert_expiry", "cert_issuer", "target_status",
           "status", "environment")


def _key(row: dict):
    return (row["asset"], row.get("record_type") or "")


def _show(value):
    return value.isoformat() if hasattr(value, "isoformat") else value


def diff_snapshots(old_rows: list, new_rows: list) -> dict:
    old = {_key(r): r for r in old_rows}
    new = {_key(r): r for r in new_rows}
    added = [{"asset": a, "record_type": t or None,
              "target": new[(a, t)].get("target"),
              "internet_facing": new[(a, t)].get("internet_facing"),
              "owner": new[(a, t)].get("owner")}
             for a, t in sorted(new.keys() - old.keys())]
    removed = [{"asset": a, "record_type": t or None,
                "target": old[(a, t)].get("target")}
               for a, t in sorted(old.keys() - new.keys())]
    changed, callouts = [], []
    for key in sorted(old.keys() & new.keys()):
        changes = {}
        for field in _FIELDS:
            if old[key].get(field) != new[key].get(field):
                changes[field] = {"old": _show(old[key].get(field)),
                                  "new": _show(new[key].get(field))}
        if not changes:
            continue
        changed.append({"asset": key[0], "record_type": key[1] or None,
                        "changes": changes})
        flip = changes.get("internet_facing")
        if flip and flip["new"] is True and flip["old"] is not True:
            callouts.append(f"{key[0]} became internet-facing "
                            f"({flip['old']} -> True)")
        if "target" in changes and key[1] == "CNAME":
            callouts.append(f"{key[0]} CNAME target changed: "
                            f"{changes['target']['old']} -> "
                            f"{changes['target']['new']}")
    return {
        "old_total": len(old_rows), "new_total": len(new_rows),
        "added": added, "removed": removed, "changed": changed,
        "callouts": callouts,
        "note": "diff of two supplied snapshots only; no live lookup "
                "performed",
    }
