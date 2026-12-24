
"""Hypothesis/results log + learnings register over supplied rows."""
from __future__ import annotations
from .ingest import get, parse_number, coverage
from .stats import significance

FIELDS = {"id": ("id", "experiment_id"), "name": ("name", "experiment", "title"),
          "hypothesis": ("hypothesis",), "status": ("status",),
          "result": ("result", "outcome"), "learning": ("learning", "learnings"),
          "decision": ("decision",),
          "control_conversions": ("control_conversions",),
          "control_visitors": ("control_visitors",),
          "variant_conversions": ("variant_conversions",),
          "variant_visitors": ("variant_visitors",)}

def results_log(ds, alpha=0.05):
    entries = []
    for r in ds["rows"]:
        cc = parse_number(get(r, "control_conversions"))
        cn = parse_number(get(r, "control_visitors"))
        vc = parse_number(get(r, "variant_conversions"))
        vn = parse_number(get(r, "variant_visitors"))
        if None in (cc, cn, vc, vn):
            stats = {"value": None, "available": False,
                     "reason": "conversion/visitor counts missing; "
                               "significance unavailable, not invented"}
        else:
            try:
                stats = significance(cc, cn, vc, vn, alpha=alpha)
            except ValueError as e:
                stats = {"value": None, "available": False, "reason": str(e)}
        entries.append({"id": get(r, *FIELDS["id"]), "name": get(r, *FIELDS["name"]),
                        "hypothesis": get(r, "hypothesis"),
                        "status": get(r, "status"), "result": get(r, "result", "outcome"),
                        "decision": get(r, "decision"), "statistics": stats})
    return {"coverage": coverage(ds, FIELDS), "experiments": entries}

def learnings_register(ds):
    items, missing = [], []
    for r in ds["rows"]:
        learning = get(r, "learning", "learnings")
        entry = {"id": get(r, *FIELDS["id"]), "name": get(r, *FIELDS["name"]),
                 "hypothesis": get(r, "hypothesis"), "result": get(r, "result", "outcome"),
                 "learning": learning, "decision": get(r, "decision")}
        (items if learning else missing).append(entry)
    return {"coverage": coverage(ds, FIELDS), "learnings": items,
            "without_learning_recorded": missing,
            "note": "Learnings are quoted from supplied rows only; blank "
                    "learnings are listed, never written for you."}
