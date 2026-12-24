"""Segmentation gap flags from the asset register + (optionally) firewall
export. Heuristics over supplied data, labeled as flags to verify -- not
proof of a live path, which would require testing Erik authorizes."""
from __future__ import annotations
from collections import defaultdict
from .assets import INTERNAL_HINTS
from .firewall import _is_allow, _net
from .ingest import truthy, unavailable

DMZ_HINTS = ("dmz", "public", "edge", "perimeter")
HIGH_CRIT = ("high", "critical", "tier0", "tier-0", "0", "1")

def segmentation_gaps(assets_ds, firewall_ds=None):
    if not assets_ds.has("segment"):
        return {"available": False,
                "reason": "asset register has no segment/zone column; segmentation cannot be assessed",
                "coverage": assets_ds.coverage()}
    rows = assets_ds.rows
    def name(r): return str(r.get("asset", r.get("ip", "?")))
    by_seg = defaultdict(list)
    for r in rows:
        by_seg[str(r.get("segment", "")).strip() or "(none)"].append(r)
    flags = []
    if "(none)" in by_seg:
        flags.append({"type": "unsegmented_assets", "severity": "medium",
                      "assets": [name(r) for r in by_seg["(none)"]],
                      "detail": "assets with no segment assignment"})
    for seg, members in by_seg.items():
        low = seg.lower()
        internet = [name(r) for r in members if truthy(r.get("internet_facing", ""))]
        highcrit = [name(r) for r in members
                    if str(r.get("criticality", "")).strip().lower() in HIGH_CRIT]
        if internet and highcrit and not any(h in low for h in DMZ_HINTS):
            flags.append({"type": "mixed_exposure_segment", "severity": "high",
                          "segment": seg, "internet_facing": internet,
                          "high_criticality": highcrit,
                          "detail": "internet-facing and high-criticality assets share a non-DMZ segment; a compromise of the exposed asset is adjacent to critical systems"})
        if internet and any(h in low for h in INTERNAL_HINTS):
            flags.append({"type": "internet_facing_in_internal_segment", "severity": "high",
                          "segment": seg, "assets": internet,
                          "detail": "internet-facing assets in an internal/trusted segment"})
        crits = {str(r.get("criticality", "")).strip().lower() for r in members if r.get("criticality")}
        if len(crits) > 2:
            flags.append({"type": "mixed_criticality_segment", "severity": "low",
                          "segment": seg, "criticalities": sorted(crits),
                          "detail": "wide criticality mix in one segment; consider splitting by tier"})
    cross = unavailable("no firewall export supplied; cross-segment rules not assessed")
    if firewall_ds is not None:
        wide = []
        seg_names = [s.lower() for s in by_seg if s != "(none)"]
        for r in firewall_ds.rows:
            if not _is_allow(r):
                continue
            src, dst = str(r.get("source", "")), str(r.get("destination", ""))
            if _net(src) is None and any(s in dst.lower() for s in seg_names):
                wide.append({"rule": str(r.get("rule_id", "?")), "destination": dst,
                             "detail": "any-source allow into a named internal segment"})
            elif (any(s in src.lower() for s in seg_names)
                  and any(s in dst.lower() for s in seg_names)
                  and src.lower() != dst.lower()
                  and str(r.get("destination_port", "")).lower() in ("any", "*", "")):
                wide.append({"rule": str(r.get("rule_id", "?")),
                             "source": src, "destination": dst,
                             "detail": "cross-segment allow on any port; segmentation is nominal, not enforced"})
        cross = {"available": True, "wide_cross_segment_rules": wide}
        for w in wide:
            flags.append({"type": "wide_cross_segment_rule", "severity": "high", **w})
    return {"available": True, "coverage": assets_ds.coverage(),
            "segments": {s: len(m) for s, m in sorted(by_seg.items())},
            "flags": flags, "cross_segment_rules": cross}
