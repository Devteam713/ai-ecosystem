"""CLI: python3 -m inventory <command> ...  JSON on stdout.
Exit 0 ok (unavailable in-band), 2 usage/input error."""
from __future__ import annotations
import argparse, json, sys
from pathlib import Path
from .core import (abc_classification, adjustment_plan, cycle_counts,
                   load_json, reorder_alerts, shrinkage, stock_levels)
EXAMPLES = Path(__file__).resolve().parent.parent / "examples"

def _demo() -> dict:
    data = load_json(EXAMPLES / "synthetic_inventory.json")
    return {"demo": True, "data_label": data["_label"],
            "stock": stock_levels(data), "cycle_counts": cycle_counts(data),
            "reorder": reorder_alerts(data), "abc": abc_classification(data),
            "shrinkage": shrinkage(data),
            "adjustment_plan_without_approval": {
                k: adjustment_plan(data)[k]
                for k in ("status", "applied", "gate")}}

def main(argv=None) -> int:
    p = argparse.ArgumentParser(prog="inventory",
        description="SKU/bin stock, movements, cycle counts, reorder "
                    "alerts, ABC, shrinkage.")
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("demo")
    for name in ("stock", "counts", "reorder", "shrinkage"):
        s = sub.add_parser(name); s.add_argument("file")
    s = sub.add_parser("abc"); s.add_argument("file")
    s.add_argument("--a-pct", type=float, default=80.0)
    s.add_argument("--b-pct", type=float, default=95.0)
    s = sub.add_parser("adjustment-plan"); s.add_argument("file")
    s.add_argument("--approve", action="store_true")
    s.add_argument("--approved-by")
    a = p.parse_args(argv)
    try:
        if a.cmd == "demo":
            out = _demo()
        else:
            data = load_json(a.file)
            label = data.get("_label") if isinstance(data, dict) else None
            if a.cmd == "stock":
                out = stock_levels(data)
            elif a.cmd == "counts":
                out = cycle_counts(data)
            elif a.cmd == "reorder":
                out = reorder_alerts(data)
            elif a.cmd == "shrinkage":
                out = shrinkage(data)
            elif a.cmd == "abc":
                out = abc_classification(data, a.a_pct, a.b_pct)
            else:
                out = adjustment_plan(data, approved=a.approve,
                                      approved_by=a.approved_by)
            if label:
                out["data_label"] = label
        print(json.dumps(out, indent=2, default=str)); return 0
    except (ValueError, OSError, KeyError, json.JSONDecodeError) as e:
        print(f"error: {e}", file=sys.stderr); return 2
if __name__ == "__main__":
    raise SystemExit(main())
