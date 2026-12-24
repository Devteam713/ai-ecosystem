"""Schema inference + column profiling. PII-shaped values are masked in
every field of the report (top values included)."""
from __future__ import annotations

from collections import Counter
from datetime import date, datetime

from .pii import mask_text, scan_column


def _as_number(v):
    if isinstance(v, bool):
        return None
    if isinstance(v, (int, float)):
        return float(v)
    if isinstance(v, str):
        try:
            return float(v.strip().replace(",", ""))
        except ValueError:
            return None
    return None


def _is_int(v) -> bool:
    if isinstance(v, bool):
        return False
    if isinstance(v, int):
        return True
    if isinstance(v, str):
        s = v.strip()
        return s.lstrip("-+").isdigit()
    return False


def _as_date(v):
    if not isinstance(v, str):
        return None
    s = v.strip()
    for parse in (date.fromisoformat, datetime.fromisoformat):
        try:
            return parse(s)
        except ValueError:
            continue
    return None


def infer_type(values: list) -> str:
    vals = [v for v in values if v is not None]
    if not vals:
        return "empty"
    if all(isinstance(v, bool) or str(v).strip().lower() in ("true", "false")
           for v in vals):
        return "boolean"
    if all(_is_int(v) for v in vals):
        return "integer"
    if all(_as_number(v) is not None for v in vals):
        return "number"
    if all(_as_date(v) is not None for v in vals):
        return "date"
    return "string"


def profile_columns(columns: list[str], rows: list[dict]) -> dict:
    total = len(rows)
    out = {}
    for col in columns:
        values = [r.get(col) for r in rows]
        non_null = [v for v in values if v is not None]
        nulls = total - len(non_null)
        distinct = len({str(v) for v in non_null})
        ctype = infer_type(values)
        entry = {
            "type": ctype,
            "count": len(non_null),
            "null_count": nulls,
            "null_pct": round(100.0 * nulls / total, 2) if total else 0.0,
            "distinct": distinct,
            "uniqueness_ratio": round(distinct / len(non_null), 4) if non_null else 0.0,
        }
        if ctype in ("integer", "number") and non_null:
            nums = [_as_number(v) for v in non_null]
            entry["min"] = min(nums)
            entry["max"] = max(nums)
            entry["mean"] = round(sum(nums) / len(nums), 4)
        elif ctype == "date" and non_null:
            dates = [str(v) for v in non_null]
            entry["min"] = min(dates)
            entry["max"] = max(dates)
        # Top values for categorical-ish columns; always masked for PII shapes.
        if distinct and distinct <= 50:
            top = Counter(str(v) for v in non_null).most_common(5)
            entry["top_values"] = [{"value": mask_text(v), "count": n}
                                   for v, n in top]
        entry["pii"] = scan_column(values)
        out[col] = entry
    return out


def profile_dataset(name: str, columns: list[str], rows: list[dict]) -> dict:
    cols = profile_columns(columns, rows)
    flagged = {c: e["pii"]["counts"] for c, e in cols.items() if e["pii"]["flagged"]}
    return {
        "dataset": name,
        "row_count": len(rows),
        "column_count": len(columns),
        "columns": cols,
        "pii_flagged_columns": flagged,
        "note": "PII is shape-detected; samples/top values are masked, raw "
                "values never appear in this report.",
    }
