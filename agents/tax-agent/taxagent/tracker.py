"""Income/deduction tracker over user-supplied CSV/JSON records.
Record fields: date, type (income|deduction|expense), category, amount,
description (optional). Rows missing type/amount are counted and named,
never guessed."""
from __future__ import annotations
import csv, io, json
from pathlib import Path

TYPES = ("income", "deduction", "expense")

def _num(v):
    if v is None or v == "": return None
    try: return float(str(v).replace("$","").replace(",","").strip("()"))
    except ValueError: return None

def load_records(path) -> dict:
    p = Path(path)
    if not p.exists(): raise ValueError(f"file not found: {path}")
    text = p.read_text(encoding="utf-8")
    synthetic = "SYNTHETIC" in text[:500].upper()
    if p.suffix.lower() == ".json":
        data = json.loads(text)
        rows = data["records"] if isinstance(data, dict) else data
        synthetic = synthetic or bool(isinstance(data, dict) and data.get("_label"))
        label = data.get("_label") if isinstance(data, dict) else None
    else:
        lines = [l for l in text.splitlines() if not l.lstrip().startswith("#")]
        rows = list(csv.DictReader(io.StringIO("\n".join(lines))))
        label = "SYNTHETIC SAMPLE DATA" if synthetic else None
    records, problems = [], []
    for i, row in enumerate(rows):
        row = {str(k).strip().lower(): v for k, v in row.items()}
        rtype = str(row.get("type") or "").strip().lower()
        amount = _num(row.get("amount"))
        if rtype not in TYPES or amount is None:
            problems.append({"row": i + 1, "reason":
                f"type={rtype or 'missing'} amount={row.get('amount')!r} - skipped, not guessed"})
            continue
        records.append({"date": (str(row["date"])[:10] if row.get("date") else None),
                        "type": rtype,
                        "category": str(row.get("category") or "uncategorized"),
                        "amount": amount,
                        "description": row.get("description") or None})
    return {"records": records, "problems": problems,
            "synthetic_sample": synthetic, "data_label": label}

def summarize(loaded: dict) -> dict:
    recs = loaded["records"]
    totals = {t: round(sum(r["amount"] for r in recs if r["type"] == t), 2)
              for t in TYPES}
    by_cat = {}
    for r in recs:
        key = f"{r['type']}:{r['category']}"
        by_cat[key] = round(by_cat.get(key, 0.0) + r["amount"], 2)
    dates = sorted(r["date"] for r in recs if r["date"])
    return {"synthetic_sample": loaded["synthetic_sample"],
            "data_label": loaded["data_label"],
            "record_count": len(recs), "skipped_rows": loaded["problems"],
            "date_range": [dates[0], dates[-1]] if dates else None,
            "totals_by_type": totals,
            "net_income_minus_deductions_expenses":
                round(totals["income"] - totals["deduction"] - totals["expense"], 2),
            "totals_by_category": dict(sorted(by_cat.items())),
            "note": "tracking totals only; deductibility/eligibility not determined here"}
