"""Fee-statement reconciliation: expected vs charged, from a supplied CSV.

Expected fee comes from an expected_fee column, or is computed as
quantity x fee_per_unit when both are supplied. Rows missing either
side are reported unavailable, not flagged as discrepancies.
"""
from __future__ import annotations

from .ingest import parse_number


def reconcile(ds, tolerance: float = 0.01) -> dict:
    if tolerance < 0:
        raise ValueError("tolerance must be >= 0")
    rows, flagged = [], []
    tot_exp = tot_chg = 0.0
    compared = 0
    for i, row in enumerate(ds.rows):
        expected = parse_number(row.get("expected_fee"))
        basis = "expected_fee column"
        if expected is None:
            qty, rate = parse_number(row.get("quantity")), \
                parse_number(row.get("fee_per_unit"))
            if qty is not None and rate is not None:
                expected, basis = qty * rate, "quantity x fee_per_unit"
        charged = parse_number(row.get("charged_fee"))
        entry = {"row": i + 1, "timestamp": row.get("timestamp"),
                 "description": row.get("description"),
                 "broker": row.get("broker"),
                 "expected_fee": round(expected, 4) if expected is not None else None,
                 "charged_fee": charged, "expected_basis": basis}
        if expected is None or charged is None:
            entry.update(status="unavailable",
                         reason=("expected fee not supplied/computable"
                                 if expected is None else "charged fee not supplied"),
                         difference=None)
        else:
            diff = round(charged - expected, 4)
            compared += 1
            tot_exp += expected
            tot_chg += charged
            entry.update(difference=diff,
                         status="discrepancy" if abs(diff) > tolerance else "ok")
            if entry["status"] == "discrepancy":
                flagged.append(entry)
        rows.append(entry)
    flagged.sort(key=lambda e: -abs(e["difference"]))
    return {
        "paper_only": True, "coverage": ds.coverage(),
        "tolerance": tolerance, "rows_total": len(rows),
        "rows_compared": compared,
        "rows_unavailable": len(rows) - compared,
        "discrepancies": len(flagged),
        "total_expected": round(tot_exp, 4) if compared else None,
        "total_charged": round(tot_chg, 4) if compared else None,
        "total_difference": round(tot_chg - tot_exp, 4) if compared else None,
        "flagged": flagged, "rows": rows,
        "note": "Difference = charged - expected. A flag means the supplied "
                "numbers disagree beyond tolerance; it does not by itself "
                "prove an overcharge (taxes, pass-through fees, or a wrong "
                "expected value can explain it).",
    }
