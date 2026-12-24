
"""Source register: provenance + reliability AS SUPPLIED.

No fetching: a reference/URL is stored as supplied text and never
retrieved. Reliability score normalizes the supplied rating only;
missing rating = unavailable, never estimated."""
from __future__ import annotations
from .ingest import get, parse_date, parse_number, coverage
from .pii import mask_text

FIELDS = {"source_id": ("source_id", "id"), "title": ("title",),
          "publisher": ("publisher", "outlet"), "reference": ("reference", "url", "ref"),
          "source_type": ("source_type", "type"),
          "published_date": ("published_date", "published"),
          "accessed_date": ("accessed_date", "accessed"),
          "reliability": ("reliability", "reliability_rating"),
          "provenance_notes": ("provenance_notes", "provenance", "notes")}
GRADE_SCORE = {"a": 95, "b": 80, "c": 60, "d": 40, "e": 20, "f": 5}
PROVENANCE_FIELDS = ("publisher", "reference", "published_date",
                     "accessed_date", "provenance_notes")

def _reliability(v):
    if v is None or str(v).strip() == "":
        return {"value": None, "available": False,
                "reason": "no reliability rating supplied; not estimated"}
    s = str(v).strip().lower()
    if s in GRADE_SCORE:
        return {"value": GRADE_SCORE[s], "available": True,
                "basis": f"supplied grade {s.upper()} normalized A=95..F=5"}
    n = parse_number(v)
    if n is not None and 1 <= n <= 5:
        return {"value": round(n / 5 * 100), "available": True,
                "basis": "supplied 1-5 rating normalized to 0-100"}
    return {"value": None, "available": False,
            "reason": f"unrecognized reliability rating {v!r}; expected A-F or 1-5"}

def source_register(ds):
    sources, skipped = [], 0
    for r in ds["rows"]:
        sid = get(r, *FIELDS["source_id"])
        if not sid:
            skipped += 1
            continue
        published = parse_date(get(r, *FIELDS["published_date"]))
        accessed = parse_date(get(r, *FIELDS["accessed_date"]))
        present = [f for f in PROVENANCE_FIELDS
                   if get(r, *FIELDS[f]) is not None]
        sources.append({
            "source_id": sid, "title": mask_text(get(r, "title")),
            "publisher": mask_text(get(r, *FIELDS["publisher"])),
            "reference_as_supplied_not_fetched": mask_text(get(r, *FIELDS["reference"])),
            "source_type": str(get(r, *FIELDS["source_type"]) or "unspecified").strip().lower(),
            "published_date": published.isoformat() if published else None,
            "accessed_date": accessed.isoformat() if accessed else None,
            "reliability": _reliability(get(r, *FIELDS["reliability"])),
            "provenance_completeness": {
                "value": round(len(present) / len(PROVENANCE_FIELDS) * 100),
                "fields_present": present,
                "fields_missing": [f for f in PROVENANCE_FIELDS if f not in present],
                "method": "share of provenance fields present; record-keeping "
                          "score, not a truth score"},
            "provenance_notes_masked": mask_text(get(r, *FIELDS["provenance_notes"])),
            "date_anomaly": ("accessed_date before published_date"
                             if published and accessed and accessed < published
                             else None)})
    by_type = {}
    for s in sources:
        by_type[s["source_type"]] = by_type.get(s["source_type"], 0) + 1
    scored = [s["reliability"]["value"] for s in sources if s["reliability"]["available"]]
    return {"coverage": coverage(ds, FIELDS), "sources": sources,
            "by_type": by_type,
            "reliability_scored": len(scored),
            "reliability_unavailable": [s["source_id"] for s in sources
                                        if not s["reliability"]["available"]],
            "mean_supplied_reliability": (round(sum(scored) / len(scored), 1)
                                          if scored else None),
            "date_anomalies": [s["source_id"] for s in sources if s["date_anomaly"]],
            "skipped_rows_no_source_id": skipped,
            "note": "Public sources as supplied; references stored, never "
                    "fetched. Reliability as supplied only."}
