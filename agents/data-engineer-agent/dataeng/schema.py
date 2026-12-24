"""Schema change tracker over supplied change records.

Breaking-ness: taken from an explicit "breaking" boolean when present;
otherwise inferred only for well-known destructive change types
(drop_column, drop_table, rename_column, type_change_narrowing) and
labeled as inferred. Anything else is "unknown", never guessed safe.
"""
from __future__ import annotations

from .registry import parse_ts, unavailable

_BREAKING_TYPES = {"drop_column", "drop_table", "rename_column",
                   "rename_table", "type_change_narrowing",
                   "add_not_null_column"}
_SAFE_TYPES = {"add_column", "add_table", "add_index",
               "type_change_widening"}


def _breaking(rec: dict) -> tuple:
    if isinstance(rec.get("breaking"), bool):
        return rec["breaking"], "explicit"
    ctype = str(rec.get("change_type") or "").lower()
    if ctype in _BREAKING_TYPES:
        return True, "inferred_from_change_type"
    if ctype in _SAFE_TYPES:
        return False, "inferred_from_change_type"
    return None, "unknown_change_type"


def schema_changes(reg, table: str | None = None) -> dict:
    if not reg.schema_changes:
        return unavailable("no 'schema_changes' section records in register")
    recs = reg.schema_changes
    if table:
        recs = [r for r in recs if r.get("table") == table]
        if not recs:
            return unavailable(f"no schema changes recorded for "
                               f"table '{table}'")
    rows = []
    for r in recs:
        breaking, basis = _breaking(r)
        rows.append({
            "table": r.get("table"),
            "change_type": r.get("change_type"),
            "column": r.get("column"),
            "detail": r.get("detail"),
            "at": r.get("at"),
            "by": r.get("by"),
            "breaking": breaking,
            "breaking_basis": basis,
        })
    rows.sort(key=lambda r: (parse_ts(r["at"]) is None,
                             parse_ts(r["at"])))
    by_table: dict[str, int] = {}
    by_type: dict[str, int] = {}
    for r in rows:
        by_table[str(r["table"] or "(unnamed)")] = \
            by_table.get(str(r["table"] or "(unnamed)"), 0) + 1
        by_type[str(r["change_type"] or "(unspecified)")] = \
            by_type.get(str(r["change_type"] or "(unspecified)"), 0) + 1
    return {
        "available": True,
        "table_filter": table,
        "count": len(rows),
        "breaking_count": sum(1 for r in rows if r["breaking"] is True),
        "non_breaking_count": sum(1 for r in rows
                                  if r["breaking"] is False),
        "breaking_unknown_count": sum(1 for r in rows
                                      if r["breaking"] is None),
        "by_table": dict(sorted(by_table.items())),
        "by_change_type": dict(sorted(by_type.items())),
        "changes": rows,
        "note": "tracker over supplied records only - no live schema "
                "was inspected; 'unknown' breaking-ness is not 'safe'",
    }
