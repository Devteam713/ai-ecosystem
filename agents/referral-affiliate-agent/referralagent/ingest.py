
"""Ingest supplied CSV/JSON. A `# SYNTHETIC` comment labels sample data.
Missing/unparsable values stay None and are reported unavailable downstream,
never invented."""
from __future__ import annotations
import csv, io, json
from datetime import date, datetime
from pathlib import Path

class IngestError(ValueError):
    """Clean user-facing input error (CLI exit 2)."""

def parse_number(v):
    if v is None or isinstance(v, bool):
        return None
    if isinstance(v, (int, float)):
        return float(v)
    s = str(v).strip().replace("$", "").replace(",", "").replace("%", "")
    if not s:
        return None
    try:
        return float(s)
    except ValueError:
        return None

def parse_date(v):
    if v is None:
        return None
    if isinstance(v, datetime):
        return v.date()
    if isinstance(v, date):
        return v
    s = str(v).strip()
    if not s:
        return None
    try:
        return datetime.fromisoformat(s.replace("Z", "+00:00")).date()
    except ValueError:
        pass
    for fmt in ("%Y-%m-%d", "%Y/%m/%d", "%m/%d/%Y", "%Y-%m"):
        try:
            return datetime.strptime(s, fmt).date()
        except ValueError:
            continue
    return None

def get(row, *names):
    """First non-empty value among alias column names (case-insensitive)."""
    lower = {str(k).strip().lower().replace(" ", "_"): v for k, v in row.items()}
    for n in names:
        v = lower.get(n)
        if v not in (None, ""):
            return v
    return None

def load_rows(path):
    p = Path(path)
    if not p.is_file():
        raise IngestError(f"file not found: {path}")
    text = p.read_text(encoding="utf-8-sig")
    synthetic = False
    if p.suffix.lower() == ".json" or text.lstrip()[:1] in "[{":
        try:
            data = json.loads(text)
        except json.JSONDecodeError as e:
            raise IngestError(f"invalid JSON: {e}") from e
        if isinstance(data, dict):
            synthetic = bool(data.get("synthetic"))
            for k in ("records", "data", "rows", "items"):
                if isinstance(data.get(k), list):
                    data = data[k]; break
            else:
                data = [data]
        if not isinstance(data, list) or not all(isinstance(r, dict) for r in data):
            raise IngestError("JSON must be a list of objects or {records:[...]}")
        rows = data
    else:
        lines = []
        for line in text.splitlines():
            if line.lstrip().startswith("#"):
                if "SYNTHETIC" in line.upper():
                    synthetic = True
                continue
            lines.append(line)
        if not lines:
            raise IngestError("CSV file has no header row")
        reader = csv.DictReader(io.StringIO("\n".join(lines)))
        if not reader.fieldnames:
            raise IngestError("CSV file has no header row")
        rows = [{(k.strip() if k else k): v for k, v in r.items() if k}
                for r in reader if any(v not in (None, "") for v in r.values())]
    # Empty register (header-only CSV / [] JSON) is an honest zero:
    # rows=[] with row_count 0, never a phantom row. A file with no
    # header/structure at all still errors above.
    if rows is None:
        raise IngestError(f"no data rows in {path}")
    return {"source": str(path), "synthetic_sample": synthetic,
            "rows": rows, "row_count": len(rows)}

def coverage(ds, required):
    present = {}
    for field, aliases in required.items():
        present[field] = sum(1 for r in ds["rows"] if get(r, *aliases) is not None)
    return {"source": ds["source"], "synthetic_sample": ds["synthetic_sample"],
            "rows": ds["row_count"],
            "field_presence": present,
            "missing_fields": [f for f, n in present.items() if n == 0]}

def unavailable(reason):
    return {"value": None, "available": False, "reason": reason}
