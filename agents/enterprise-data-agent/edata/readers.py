"""File readers: CSV / JSON / SQLite. Stdlib only, read-only."""
from __future__ import annotations

import csv
import json
import sqlite3
from pathlib import Path

FORMATS = {"csv", "json", "sqlite"}
_EXT = {".csv": "csv", ".json": "json", ".db": "sqlite",
        ".sqlite": "sqlite", ".sqlite3": "sqlite"}


class DataError(Exception):
    """Clean, user-facing input error (CLI exit 2)."""


def detect_format(path: str, fmt: str | None = None) -> str:
    if fmt:
        fmt = fmt.lower()
        if fmt not in FORMATS:
            raise DataError(f"unknown format {fmt!r}; expected one of {sorted(FORMATS)}")
        return fmt
    ext = Path(path).suffix.lower()
    if ext not in _EXT:
        raise DataError(f"cannot infer format from {path!r}; pass --format csv|json|sqlite")
    return _EXT[ext]


def _clean(v):
    if isinstance(v, str) and v.strip() == "":
        return None
    return v


def sqlite_tables(path: str) -> list[str]:
    con = sqlite3.connect(f"file:{Path(path).resolve()}?mode=ro", uri=True)
    try:
        rows = con.execute(
            "SELECT name FROM sqlite_master WHERE type='table' "
            "AND name NOT LIKE 'sqlite_%' ORDER BY name").fetchall()
    except sqlite3.Error as e:
        raise DataError(f"cannot read sqlite file {path}: {e}") from e
    finally:
        con.close()
    return [r[0] for r in rows]


def _read_csv(path: str):
    with open(path, newline="", encoding="utf-8-sig") as f:
        reader = csv.DictReader(f)
        if not reader.fieldnames:
            raise DataError(f"{path}: CSV has no header row")
        columns = [c for c in reader.fieldnames if c is not None]
        rows = [{c: _clean(r.get(c)) for c in columns} for r in reader]
    return columns, rows


def _read_json(path: str):
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as e:
        raise DataError(f"{path}: invalid JSON: {e}") from e
    if isinstance(data, dict) and isinstance(data.get("rows"), list):
        data = data["rows"]
    if not isinstance(data, list) or not all(isinstance(r, dict) for r in data):
        raise DataError(f"{path}: JSON dataset must be a list of objects "
                        "(or {\"rows\": [...]})")
    columns: list[str] = []
    for r in data:
        for k in r:
            if k not in columns:
                columns.append(k)
    rows = [{c: _clean(r.get(c)) for c in columns} for r in data]
    return columns, rows


def _read_sqlite(path: str, table: str | None):
    tables = sqlite_tables(path)
    if not tables:
        raise DataError(f"{path}: no user tables in sqlite file")
    if table is None:
        table = tables[0]
    if table not in tables:  # allowlist: identifier only ever from sqlite_master
        raise DataError(f"table {table!r} not in {path}; tables: {tables}")
    con = sqlite3.connect(f"file:{Path(path).resolve()}?mode=ro", uri=True)
    con.row_factory = sqlite3.Row
    try:
        cur = con.execute(f'SELECT * FROM "{table}"')
        columns = [d[0] for d in cur.description]
        rows = [{c: _clean(r[c]) for c in columns} for r in cur.fetchall()]
    finally:
        con.close()
    return columns, rows


def load_rows(path: str, fmt: str | None = None, table: str | None = None):
    """Return (columns, rows-as-dicts). Empty string counts as null."""
    fmt = detect_format(path, fmt)
    if not Path(path).is_file():
        raise DataError(f"dataset file not found: {path}")
    if fmt == "csv":
        return _read_csv(path)
    if fmt == "json":
        return _read_json(path)
    return _read_sqlite(path, table)
