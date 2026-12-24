
"""Claim verification log + contradiction flags over supplied stances.

Status summarizes supplied stances only (supported / contradicted /
unverified); it is bookkeeping, not a truth determination."""
from __future__ import annotations
from .ingest import get, coverage
from .pii import mask_text

FIELDS = {"claim_id": ("claim_id", "id"), "claim": ("claim",),
          "source_id": ("source_id", "source"), "stance": ("stance",)}
STANCES = {"supports", "contradicts", "mentions"}

def _claims(ds):
    claims, order, skipped = {}, [], 0
    for r in ds["rows"]:
        cid = get(r, *FIELDS["claim_id"])
        if not cid:
            skipped += 1
            continue
        if cid not in claims:
            claims[cid] = {"claim_id": cid, "claim": mask_text(get(r, "claim")),
                           "sources": []}
            order.append(cid)
        stance = str(get(r, "stance") or "").strip().lower()
        claims[cid]["sources"].append({
            "source_id": get(r, *FIELDS["source_id"]),
            "stance_as_supplied": stance if stance in STANCES else None})
    out = []
    for cid in order:
        c = claims[cid]
        counts = {s: sum(1 for x in c["sources"] if x["stance_as_supplied"] == s)
                  for s in sorted(STANCES)}
        c["stance_counts"] = counts
        if counts["contradicts"]:
            c["status"] = "contradicted"
        elif counts["supports"]:
            c["status"] = "supported"
        else:
            c["status"] = "unverified"
        c["status_basis"] = "summary of supplied stances only; not a truth determination"
        out.append(c)
    return out, skipped

def claim_log(ds):
    claims, skipped = _claims(ds)
    by_status = {}
    for c in claims:
        by_status[c["status"]] = by_status.get(c["status"], 0) + 1
    return {"coverage": coverage(ds, FIELDS), "claims": claims,
            "by_status": by_status, "skipped_rows_no_claim_id": skipped,
            "note": "Stances as supplied; status is bookkeeping over those "
                    "stances, not verification against live sources."}

def contradiction_flags(ds):
    claims, skipped = _claims(ds)
    flags = []
    for c in claims:
        counts = c["stance_counts"]
        if counts["supports"] and counts["contradicts"]:
            flags.append({"claim_id": c["claim_id"], "flag": "sources_disagree",
                          "detail": f"{counts['supports']} supporting vs "
                                    f"{counts['contradicts']} contradicting "
                                    "supplied source(s); human must resolve",
                          "sources": c["sources"]})
        bearing = counts["supports"] + counts["contradicts"]
        if bearing == 1:
            flags.append({"claim_id": c["claim_id"], "flag": "single_source",
                          "detail": "claim rests on one bearing source as supplied",
                          "sources": c["sources"]})
        if bearing == 0:
            flags.append({"claim_id": c["claim_id"], "flag": "no_bearing_source",
                          "detail": "no supplied source supports or contradicts; "
                                    "status unverified",
                          "sources": c["sources"]})
    return {"coverage": coverage(ds, FIELDS), "flags": flags,
            "flagged_claims": sorted({f["claim_id"] for f in flags}),
            "skipped_rows_no_claim_id": skipped,
            "note": "Flags point at supplied records to re-examine; "
                    "they resolve nothing and draw no legal conclusions."}
