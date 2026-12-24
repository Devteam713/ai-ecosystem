"""Data-quality checks with a weighted 0-100 score and per-check results.

Checks: completeness, exact duplicates, key duplicates (optional),
user-defined range/format/allowed-values/not-null/unique rules, and
freshness (file mtime vs SLA hours). Violation *counts* are reported;
raw offending values never are.
"""
from __future__ import annotations

import re
import time
from pathlib import Path

from .profile import _as_number
from .readers import DataError

RULE_TYPES = {"range", "format", "allowed_values", "not_null", "unique"}


def _check(name, score, passed, detail):
    return {"name": name, "status": "pass" if passed else "fail",
            "score": round(max(0.0, min(1.0, score)), 4), "detail": detail}


def _rule_check(rule: dict, columns, rows) -> dict:
    if not isinstance(rule, dict):
        raise DataError(f"quality rule must be a JSON object, got {rule!r}")
    col, rtype = rule.get("column"), rule.get("type")
    if col not in columns:
        raise DataError(f"rule column {col!r} not in dataset columns {columns}")
    if rtype not in RULE_TYPES:
        raise DataError(f"rule type must be one of {sorted(RULE_TYPES)}, got {rtype!r}")
    values = [r.get(col) for r in rows]
    non_null = [v for v in values if v is not None]
    name = f"rule:{rtype}:{col}"
    if rtype == "not_null":
        bad = len(values) - len(non_null)
        return _check(name, 1 - bad / len(values) if values else 1, bad == 0,
                      {"violations": bad})
    if rtype == "unique":
        seen, dup = set(), 0
        for v in non_null:
            if str(v) in seen:
                dup += 1
            seen.add(str(v))
        return _check(name, 1 - dup / len(non_null) if non_null else 1, dup == 0,
                      {"duplicate_values": dup})
    if rtype == "range":
        lo, hi = rule.get("min"), rule.get("max")
        if lo is None and hi is None:
            raise DataError("range rule needs min and/or max")
        bad = unparseable = 0
        for v in non_null:
            n = _as_number(v)
            if n is None:
                unparseable += 1
            elif (lo is not None and n < lo) or (hi is not None and n > hi):
                bad += 1
        total_bad = bad + unparseable
        return _check(name, 1 - total_bad / len(non_null) if non_null else 1,
                      total_bad == 0,
                      {"min": lo, "max": hi, "violations": bad,
                       "non_numeric": unparseable})
    if rtype == "format":
        pattern = rule.get("pattern")
        if not pattern:
            raise DataError("format rule needs a regex pattern")
        try:
            rx = re.compile(pattern)
        except re.error as e:
            raise DataError(f"invalid format regex {pattern!r}: {e}") from e
        bad = sum(1 for v in non_null if not rx.search(str(v)))
        return _check(name, 1 - bad / len(non_null) if non_null else 1, bad == 0,
                      {"pattern": pattern, "violations": bad})
    # allowed_values
    allowed = rule.get("values")
    if not isinstance(allowed, list) or not allowed:
        raise DataError("allowed_values rule needs a non-empty values list")
    allowed_set = {str(a) for a in allowed}
    bad = sum(1 for v in non_null if str(v) not in allowed_set)
    return _check(name, 1 - bad / len(non_null) if non_null else 1, bad == 0,
                  {"allowed": allowed, "violations": bad})


def quality_report(name: str, path: str, columns, rows, rules=None,
                   key: str | None = None, sla_hours: float | None = None,
                   min_completeness: float = 0.95, now: float | None = None) -> dict:
    checks = []
    total_cells = len(rows) * len(columns)
    null_cells = sum(1 for r in rows for c in columns if r.get(c) is None)
    completeness = 1 - null_cells / total_cells if total_cells else 1.0
    per_col_nulls = {c: sum(1 for r in rows if r.get(c) is None) for c in columns}
    checks.append(_check("completeness", completeness,
                         completeness >= min_completeness,
                         {"null_cells": null_cells, "total_cells": total_cells,
                          "nulls_by_column": per_col_nulls,
                          "min_completeness": min_completeness}))

    seen, exact_dups = set(), 0
    for r in rows:
        sig = tuple(str(r.get(c)) for c in columns)
        if sig in seen:
            exact_dups += 1
        seen.add(sig)
    checks.append(_check("duplicates_exact",
                         1 - exact_dups / len(rows) if rows else 1,
                         exact_dups == 0, {"duplicate_rows": exact_dups}))

    if key:
        if key not in columns:
            raise DataError(f"key column {key!r} not in dataset columns {columns}")
        seen_k, key_dups, null_keys = set(), 0, 0
        for r in rows:
            v = r.get(key)
            if v is None:
                null_keys += 1
            elif str(v) in seen_k:
                key_dups += 1
            else:
                seen_k.add(str(v))
        bad = key_dups + null_keys
        checks.append(_check(f"duplicates_key:{key}",
                             1 - bad / len(rows) if rows else 1, bad == 0,
                             {"duplicate_keys": key_dups, "null_keys": null_keys}))

    for rule in rules or []:
        checks.append(_rule_check(rule, columns, rows))

    # Freshness: file mtime vs SLA. No SLA -> reported, excluded from score.
    try:
        mtime = Path(path).stat().st_mtime
    except OSError as e:
        raise DataError(f"cannot stat dataset file {path}: {e}") from e
    age_hours = ((now if now is not None else time.time()) - mtime) / 3600.0
    if sla_hours is None:
        checks.append({"name": "freshness", "status": "skipped", "score": None,
                       "detail": {"age_hours": round(age_hours, 3),
                                  "sla_hours": None,
                                  "note": "no SLA given; excluded from score"}})
    else:
        fresh = age_hours <= sla_hours
        checks.append(_check("freshness", 1.0 if fresh else 0.0, fresh,
                             {"age_hours": round(age_hours, 3),
                              "sla_hours": sla_hours}))

    scored = [c for c in checks if c["score"] is not None]
    score = round(100.0 * sum(c["score"] for c in scored) / len(scored), 2) if scored else 100.0
    return {
        "dataset": name, "row_count": len(rows), "column_count": len(columns),
        "quality_score": score,
        "passed": all(c["status"] != "fail" for c in checks),
        "checks": checks,
        "note": "Score is the unweighted mean of scored checks x100; "
                "skipped checks are excluded. Counts only, no raw values.",
    }
