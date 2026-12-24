"""Network asset / segment register from a supplied inventory export."""
from __future__ import annotations
from collections import Counter
from .ingest import truthy, unavailable

INTERNAL_HINTS = ("internal", "lan", "trusted", "corp", "private", "mgmt", "management", "server")

def asset_register(ds):
    if not ds.has("asset") and not ds.has("ip"):
        return {"available": False, "reason": "no asset/hostname or ip column mapped",
                "coverage": ds.coverage()}
    rows = ds.rows
    def counts(field):
        if not ds.has(field):
            return unavailable(f"no {field} column in supplied export")
        c = Counter(str(r.get(field, "unknown")).strip() or "unknown" for r in rows)
        return {"available": True, "counts": dict(c.most_common())}
    names = [str(r.get("asset", r.get("ip", ""))) for r in rows]
    dupes = sorted(n for n, c in Counter(names).items() if n and c > 1)
    unsegmented = [names[i] for i, r in enumerate(rows) if not r.get("segment")] \
        if ds.has("segment") else unavailable("no segment/zone column supplied")
    no_owner = [names[i] for i, r in enumerate(rows) if not r.get("owner")] \
        if ds.has("owner") else unavailable("no owner column supplied")
    internet = []
    if ds.has("internet_facing"):
        internet = [names[i] for i, r in enumerate(rows) if truthy(r.get("internet_facing", ""))]
    flags = []
    if isinstance(unsegmented, list) and unsegmented:
        flags.append({"type": "unsegmented_assets", "severity": "medium",
                      "assets": unsegmented,
                      "detail": "assets with no segment/zone in the register"})
    if dupes:
        flags.append({"type": "duplicate_asset_names", "severity": "low", "assets": dupes,
                      "detail": "same asset name appears more than once; register may be stale"})
    if isinstance(no_owner, list) and no_owner:
        flags.append({"type": "assets_without_owner", "severity": "low", "assets": no_owner,
                      "detail": "no accountable owner recorded"})
    # internet-facing asset sitting in an internal-sounding segment
    if ds.has("segment") and ds.has("internet_facing"):
        bad = [names[i] for i, r in enumerate(rows)
               if truthy(r.get("internet_facing", ""))
               and any(h in str(r.get("segment", "")).lower() for h in INTERNAL_HINTS)]
        if bad:
            flags.append({"type": "internet_facing_in_internal_segment", "severity": "high",
                          "assets": bad,
                          "detail": "internet-facing assets registered in an internal/trusted segment; verify DMZ placement"})
    return {"available": True, "coverage": ds.coverage(), "asset_count": len(rows),
            "by_segment": counts("segment"), "by_type": counts("asset_type"),
            "by_criticality": counts("criticality"), "by_owner": counts("owner"),
            "internet_facing": ({"available": True, "count": len(internet), "assets": internet}
                                if ds.has("internet_facing")
                                else unavailable("no internet_facing column supplied")),
            "flags": flags}
