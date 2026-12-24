"""Pearson correlation between currency pairs from supplied price series.

Input CSV: header row, first column date/label, one column per pair
(e.g. date,EURUSD,GBPUSD,USDJPY). Lines starting with '#' are comments;
a '# SYNTHETIC' comment labels the data synthetic in every output.
Input JSON: {"EURUSD": [prices...], ...} or [{"date":..,"EURUSD":..},..].

basis="returns" (default) correlates period-to-period % changes, the
usual choice; basis="price" correlates raw levels (can mislead when
both series trend). Zero-variance or <3 points -> unavailable, not 0.
"""
from __future__ import annotations

import csv
import json
import math
from pathlib import Path


def pearson(xs, ys):
    if len(xs) != len(ys):
        raise ValueError("series lengths differ")
    n = len(xs)
    if n < 3:
        return None
    mx, my = sum(xs) / n, sum(ys) / n
    sxy = sum((x - mx) * (y - my) for x, y in zip(xs, ys))
    sxx = sum((x - mx) ** 2 for x in xs)
    syy = sum((y - my) ** 2 for y in ys)
    if sxx == 0 or syy == 0:
        return None
    return sxy / math.sqrt(sxx * syy)


def load_series(path) -> tuple[dict, bool]:
    """Return ({pair: [floats]}, synthetic_labelled)."""
    p = Path(path)
    text = p.read_text()
    synthetic = "SYNTHETIC" in text[:2000].upper()
    if p.suffix.lower() == ".json":
        data = json.loads(text)
        if isinstance(data, dict) and "series" in data:
            synthetic = synthetic or bool(data.get("synthetic"))
            data = data["series"]
        if isinstance(data, dict):
            return ({k.upper(): [float(v) for v in vals]
                     for k, vals in data.items()}, synthetic)
        if isinstance(data, list) and data and isinstance(data[0], dict):
            keys = [k for k in data[0]
                    if k.lower() not in ("date", "time", "timestamp")]
            return ({k.upper(): [float(r[k]) for r in data] for k in keys},
                    synthetic)
        raise ValueError("JSON must be {pair: [prices]} or a list of row objects")
    rows = [ln for ln in text.splitlines()
            if ln.strip() and not ln.lstrip().startswith("#")]
    if len(rows) < 2:
        raise ValueError("CSV needs a header row plus data rows")
    reader = csv.DictReader(rows)
    fields = [f for f in reader.fieldnames
              if f and f.strip().lower() not in ("date", "time", "timestamp")]
    if len(fields) < 2:
        raise ValueError("CSV needs at least two pair columns")
    series = {f.strip().upper(): [] for f in fields}
    for row in reader:
        for f in fields:
            try:
                series[f.strip().upper()].append(float(row[f]))
            except (TypeError, ValueError):
                raise ValueError(f"non-numeric price in column {f!r}: {row[f]!r}")
    return series, synthetic


def correlation_matrix(path, basis="returns") -> dict:
    if basis not in ("returns", "price"):
        raise ValueError("basis must be returns or price")
    series, synthetic = load_series(path)
    lengths = {len(v) for v in series.values()}
    if len(lengths) != 1:
        raise ValueError("all series must have equal length")
    n = lengths.pop()
    work = {}
    for k, vals in series.items():
        if basis == "returns":
            if any(v == 0 for v in vals):
                raise ValueError(f"{k} contains a zero price")
            work[k] = [(vals[i] / vals[i - 1] - 1.0) for i in range(1, n)]
        else:
            work[k] = list(vals)
    pairs = sorted(work)
    matrix, notes = {}, []
    for a in pairs:
        matrix[a] = {}
        for b in pairs:
            r = 1.0 if a == b else pearson(work[a], work[b])
            matrix[a][b] = round(r, 4) if r is not None else None
            if r is None and a < b:
                notes.append(f"{a}/{b}: unavailable (zero variance or <3 points)")
    return {
        "data_label": ("SYNTHETIC SAMPLE DATA" if synthetic
                       else "user-supplied file"),
        "basis": basis, "points_per_series": n,
        "observations_used": len(next(iter(work.values()))),
        "pairs": pairs, "correlation": matrix, "notes": notes,
        "note": "Correlation of supplied history only; it changes over "
                "time and does not predict co-movement or profit.",
    }
