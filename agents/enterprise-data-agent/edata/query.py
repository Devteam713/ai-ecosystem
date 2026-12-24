"""Safe filtered query over CSV/JSON (in memory) and SQLite (parameterized).

No raw SQL ever reaches the database: columns and operators are
allowlisted against the dataset schema, values are bound parameters
(SQLite) or literal comparisons (files). A filter value like
``x' OR '1'='1`` is just a string that matches nothing.
"""
from __future__ import annotations

import re
import sqlite3
from pathlib import Path

from .pii import mask_text
from .profile import _as_number
from .readers import DataError, load_rows, sqlite_tables

OPERATORS = {"=", "!=", "<", "<=", ">", ">=", "contains", "startswith"}
_FILTER = re.compile(r"^\s*([A-Za-z0-9_.-]+)\s*(>=|<=|!=|=|<|>|contains|startswith)\s+(.+?)\s*$")
MAX_LIMIT = 10000


def parse_filter(text: str) -> tuple[str, str, str]:
    m = _FILTER.match(text or "")
    if not m:
        raise DataError(f"cannot parse filter {text!r}; expected "
                        "'column op value' with op in "
                        f"{sorted(OPERATORS)}")
    col, op, value = m.groups()
    if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
        value = value[1:-1]
    return col, op, value


def _validate(columns, filters, select, order_by, limit):
    for col, op, _ in filters:
        if col not in columns:
            raise DataError(f"filter column {col!r} not in dataset columns {columns}")
        if op not in OPERATORS:
            raise DataError(f"operator {op!r} not allowed; {sorted(OPERATORS)}")
    for col in select or []:
        if col not in columns:
            raise DataError(f"select column {col!r} not in dataset columns {columns}")
    if order_by and order_by not in columns:
        raise DataError(f"order-by column {order_by!r} not in dataset columns {columns}")
    if not isinstance(limit, int) or limit < 1 or limit > MAX_LIMIT:
        raise DataError(f"limit must be 1..{MAX_LIMIT}")


def _matches(row_val, op, value: str) -> bool:
    if row_val is None:
        return op == "!="
    rn, vn = _as_number(row_val), _as_number(value)
    if op in ("contains", "startswith"):
        s = str(row_val)
        return value in s if op == "contains" else s.startswith(value)
    if rn is not None and vn is not None:
        left, right = rn, vn
    else:
        left, right = str(row_val), value
    return {"=": left == right, "!=": left != right, "<": left < right,
            "<=": left <= right, ">": left > right, ">=": left >= right}[op]


def _sort_key(v):
    n = _as_number(v)
    return (v is None, n if n is not None else 0.0, "" if n is not None else str(v))


def _finish(rows, select, mask_pii, meta):
    cols = select or meta["columns"]
    out = []
    for r in rows:
        rec = {}
        for c in cols:
            v = r.get(c)
            rec[c] = mask_text(v) if (mask_pii and isinstance(v, str)) else v
        out.append(rec)
    return {**meta, "columns": cols, "returned": len(out), "rows": out,
            "pii_masked": bool(mask_pii)}


def query_dataset(record: dict, filters=None, select=None, limit: int = 100,
                  order_by: str | None = None, desc: bool = False,
                  mask_pii: bool = False) -> dict:
    """filters: list of (column, op, value) tuples (see parse_filter)."""
    filters = list(filters or [])
    path, fmt, table = record["path"], record["format"], record.get("table")
    meta = {"dataset": record["name"],
            "filters": [{"column": c, "op": o} for c, o, _ in filters],
            "limit": limit}

    if fmt == "sqlite":
        tables = sqlite_tables(path)
        table = table or (tables[0] if tables else None)
        if table not in tables:
            raise DataError(f"table {table!r} not in {path}; tables: {tables}")
        con = sqlite3.connect(f"file:{Path(path).resolve()}?mode=ro", uri=True)
        con.row_factory = sqlite3.Row
        try:
            columns = [r[1] for r in con.execute(f'PRAGMA table_info("{table}")')]
            _validate(columns, filters, select, order_by, limit)
            where, params = [], []
            for col, op, value in filters:
                if op == "contains":
                    where.append(f'instr(CAST("{col}" AS TEXT), ?) > 0')
                elif op == "startswith":
                    where.append(f'substr(CAST("{col}" AS TEXT), 1, length(?)) = ?')
                    params.append(value)
                else:
                    where.append(f'"{col}" {op} ?')
                params.append(value)
            sql = f'SELECT * FROM "{table}"'
            if where:
                sql += " WHERE " + " AND ".join(where)
            if order_by:
                sql += f' ORDER BY "{order_by}" {"DESC" if desc else "ASC"}'
            sql += " LIMIT ?"
            params.append(limit)
            rows = [dict(r) for r in con.execute(sql, params).fetchall()]
        finally:
            con.close()
        return _finish(rows, select, mask_pii, {**meta, "columns": columns})

    columns, rows = load_rows(path, fmt, table)
    _validate(columns, filters, select, order_by, limit)
    matched = [r for r in rows
               if all(_matches(r.get(c), o, v) for c, o, v in filters)]
    if order_by:
        matched.sort(key=lambda r: _sort_key(r.get(order_by)), reverse=desc)
    return _finish(matched[:limit], select, mask_pii,
                   {**meta, "columns": columns, "matched": len(matched)})


def render_table(result: dict) -> str:
    cols, rows = result["columns"], result["rows"]
    if not cols:
        return "(no columns)"
    widths = [max(len(c), *(len("" if r.get(c) is None else str(r.get(c)))
                             for r in rows)) if rows else len(c) for c in cols]
    def line(vals):
        return " | ".join(str(v).ljust(w) for v, w in zip(vals, widths))
    out = [line(cols), "-+-".join("-" * w for w in widths)]
    out += [line(["" if r.get(c) is None else r.get(c) for c in cols]) for r in rows]
    out.append(f"({result['returned']} rows)")
    return "\n".join(out)
