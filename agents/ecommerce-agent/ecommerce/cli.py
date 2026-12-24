"""CLI: python3 -m ecommerce <command>. JSON stdout; exit 2 on input error."""
from __future__ import annotations
import argparse, json, sys
from pathlib import Path
from .core import (catalog_summary, margin_calc, price_for_target_margin,
                   inventory_alerts, order_analytics, listing_quality)
EXAMPLES = Path(__file__).resolve().parent.parent / "examples"

def demo():
    d = json.loads((EXAMPLES / "synthetic_catalog.json").read_text())
    orders = (EXAMPLES / "synthetic_orders.csv").read_text()
    return {"demo": True, "data_label": d["_label"],
            "catalog": catalog_summary(d["products"]),
            "margin_example": margin_calc(60, 24, fee_pct=3, fee_flat=0.30),
            "price_for_50pct_margin": price_for_target_margin(24, 50, fee_pct=3, fee_flat=0.30),
            "inventory_alerts": inventory_alerts(d["products"]),
            "orders": order_analytics(orders),
            "listing_quality": listing_quality(d["listing"])}

def main(argv=None):
    p = argparse.ArgumentParser(prog="ecommerce", description="E-commerce math over supplied data. No store connection.")
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("demo", help="labeled synthetic sample")
    for name in ("catalog", "inventory", "listing"):
        sp = sub.add_parser(name); sp.add_argument("file", help="JSON input file")
    sp = sub.add_parser("orders"); sp.add_argument("file", help="orders CSV")
    sp = sub.add_parser("margin"); sp.add_argument("price", type=float)
    sp.add_argument("cost", type=float); sp.add_argument("--fee-pct", type=float, default=0)
    sp.add_argument("--fee-flat", type=float, default=0)
    sp = sub.add_parser("price-for-margin"); sp.add_argument("cost", type=float)
    sp.add_argument("target_margin_pct", type=float)
    sp.add_argument("--fee-pct", type=float, default=0)
    sp.add_argument("--fee-flat", type=float, default=0)
    a = p.parse_args(argv)
    try:
        if a.cmd == "demo": out = demo()
        elif a.cmd == "margin": out = margin_calc(a.price, a.cost, a.fee_pct, a.fee_flat)
        elif a.cmd == "price-for-margin":
            out = price_for_target_margin(a.cost, a.target_margin_pct, a.fee_pct, a.fee_flat)
        elif a.cmd == "orders":
            out = order_analytics(Path(a.file).read_text(encoding="utf-8"))
        else:
            d = json.loads(Path(a.file).read_text(encoding="utf-8"))
            products = d.get("products", d if isinstance(d, list) else [])
            if a.cmd == "catalog": out = catalog_summary(products)
            elif a.cmd == "inventory": out = inventory_alerts(products)
            else: out = listing_quality(d.get("listing", d))
        print(json.dumps(out, indent=2, default=str)); return 0
    except (ValueError, KeyError, OSError, json.JSONDecodeError) as e:
        print(f"error: {e}", file=sys.stderr); return 2

if __name__ == "__main__":
    raise SystemExit(main())
