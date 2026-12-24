
"""Allegation/evidence matrix + findings DRAFT.

Stance and determination are reported AS SUPPLIED ONLY. A missing
determination is unavailable and is never inferred from evidence stance.
No legal conclusions are drawn anywhere in this module."""
from __future__ import annotations
from .ingest import get, coverage
from .pii import mask_text

FIELDS = {"allegation_id": ("allegation_id", "id"), "case_id": ("case_id",),
          "allegation": ("allegation", "claim"), "evidence_ref": ("evidence_ref", "evidence"),
          "evidence_type": ("evidence_type", "type"), "stance": ("stance",),
          "determination": ("determination", "finding")}
STANCES = {"supports", "contradicts", "neutral"}
DETERMINATIONS = {"substantiated", "unsubstantiated", "inconclusive"}

def _norm(v, allowed):
    s = str(v or "").strip().lower()
    return s if s in allowed else None

def allegation_matrix(ds):
    allegations, order, skipped = {}, [], 0
    for r in ds["rows"]:
        aid = get(r, *FIELDS["allegation_id"])
        if not aid:
            skipped += 1
            continue
        if aid not in allegations:
            allegations[aid] = {"allegation_id": aid, "case_id": get(r, "case_id"),
                                "allegation": mask_text(get(r, *FIELDS["allegation"])),
                                "evidence": [], "_determinations": set()}
            order.append(aid)
        a = allegations[aid]
        det = _norm(get(r, *FIELDS["determination"]), DETERMINATIONS)
        if det:
            a["_determinations"].add(det)
        ref = get(r, *FIELDS["evidence_ref"])
        if ref:
            a["evidence"].append({"evidence_ref": mask_text(ref),
                                  "evidence_type": str(get(r, *FIELDS["evidence_type"]) or "unspecified").strip().lower(),
                                  "stance_as_supplied": _norm(get(r, "stance"), STANCES)})
    out = []
    for aid in order:
        a = allegations[aid]
        dets = a.pop("_determinations")
        if len(dets) == 1:
            a["determination"] = {"value": next(iter(dets)), "available": True,
                                  "basis": "as supplied by investigator"}
        elif len(dets) > 1:
            a["determination"] = {"value": None, "available": False,
                                  "reason": "conflicting determinations supplied: "
                                            + ", ".join(sorted(dets)) + "; human must resolve"}
        else:
            a["determination"] = {"value": None, "available": False,
                                  "reason": "no determination supplied; not inferred "
                                            "from evidence stance"}
        a["evidence_count"] = len(a["evidence"])
        a["stance_counts"] = {s: sum(1 for e in a["evidence"]
                                     if e["stance_as_supplied"] == s)
                              for s in sorted(STANCES)}
        out.append(a)
    return {"coverage": coverage(ds, FIELDS), "allegations": out,
            "allegations_without_evidence": [a["allegation_id"] for a in out
                                             if a["evidence_count"] == 0],
            "determinations_supplied": sum(1 for a in out if a["determination"]["available"]),
            "skipped_rows_no_allegation_id": skipped,
            "note": "Stance and determination as supplied only; no legal "
                    "conclusions drawn by this tool."}

def findings_draft(ds):
    m = allegation_matrix(ds)
    sections = []
    for a in m["allegations"]:
        det = a["determination"]
        sections.append({
            "allegation_id": a["allegation_id"], "case_id": a["case_id"],
            "allegation": a["allegation"],
            "evidence_considered": a["evidence"],
            "determination_as_supplied": det["value"] if det["available"] else None,
            "determination_note": ("Determination recorded as supplied by the "
                                   "investigator." if det["available"] else
                                   "Unavailable — " + det["reason"] + ".")})
    return {"document_status": "DRAFT - for human review only",
            "disclaimer": "This draft organizes supplied records. It draws no "
                          "legal conclusions, is not legal advice, and does not "
                          "determine credibility, policy violations, or outcomes. "
                          "Determinations appear only as supplied by the "
                          "investigator; missing determinations are unavailable.",
            "synthetic_sample": ds["synthetic_sample"],
            "sections": sections,
            "open_items": {
                "allegations_without_evidence": m["allegations_without_evidence"],
                "allegations_without_supplied_determination":
                    [s["allegation_id"] for s in sections
                     if s["determination_as_supplied"] is None]}}
