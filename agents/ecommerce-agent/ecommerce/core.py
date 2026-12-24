"""E-commerce math over user-supplied catalog/order data. No store
connection is built or claimed; missing fields are unavailable."""
from __future__ import annotations
import csv, io
from collections import Counter, defaultdict

def catalog_summary(products):
    """products: [{sku, name?, price, cost?, stock?}]"""
    seen, rows, issues = set(), [], []
    for p in products:
        sku = p.get("sku")
        if not sku: issues.append({"issue": "missing_sku", "product": p}); continue
        if sku in seen: issues.append({"issue": "duplicate_sku", "sku": sku})
        seen.add(sku)
        price, cost = p.get("price"), p.get("cost")
        rows.append({"sku": sku, "name": p.get("name"),
            "price": float(price) if price is not None else None,
            "cost": float(cost) if cost is not None else None,
            "stock": p.get("stock"),
            "margin_pct": round(100 * (float(price) - float(cost)) / float(price), 2)
                          if price and cost is not None else None})
    return {"product_count": len(rows), "products": rows, "issues": issues,
            "inventory_value_at_cost": round(sum(
                float(p["cost"]) * int(p["stock"]) for p in products
                if p.get("cost") is not None and p.get("stock") is not None), 2)}

def margin_calc(price, cost, fee_pct=0.0, fee_flat=0.0):
    price, cost = float(price), float(cost)
    if price <= 0: raise ValueError("price must be positive")
    fees = price * float(fee_pct) / 100 + float(fee_flat)
    profit = price - cost - fees
    return {"price": price, "cost": cost, "fees": round(fees, 2),
            "profit_per_unit": round(profit, 2),
            "margin_pct": round(100 * profit / price, 2),
            "markup_pct": round(100 * (price - cost) / cost, 2) if cost else None}

def price_for_target_margin(cost, target_margin_pct, fee_pct=0.0, fee_flat=0.0):
    """price s.t. (price-cost-fees)/price = target. Fees: % of price + flat."""
    denom = 1 - float(target_margin_pct) / 100 - float(fee_pct) / 100
    if denom <= 0: raise ValueError("target margin + fee % must be under 100")
    price = (float(cost) + float(fee_flat)) / denom
    return {"cost": float(cost), "target_margin_pct": float(target_margin_pct),
            "fee_pct": float(fee_pct), "fee_flat": float(fee_flat),
            "required_price": round(price, 2),
            "check": margin_calc(round(price, 2), cost, fee_pct, fee_flat)}

def inventory_alerts(products, default_reorder_point=5, target_stock=None):
    alerts = []
    for p in products:
        if p.get("stock") is None:
            alerts.append({"sku": p.get("sku"), "alert": "stock_unknown",
                           "reason": "stock not supplied"}); continue
        rp = int(p.get("reorder_point", default_reorder_point))
        if int(p["stock"]) <= rp:
            target = int(target_stock or p.get("target_stock") or rp * 2)
            alerts.append({"sku": p.get("sku"), "stock": int(p["stock"]),
                           "reorder_point": rp,
                           "alert": "out_of_stock" if int(p["stock"]) == 0 else "low_stock",
                           "suggested_reorder_qty": max(target - int(p["stock"]), 0)})
    return {"alerts": alerts, "alert_count": len(alerts),
            "note": "suggestion only - nothing is ordered automatically"}

def order_analytics(csv_text):
    """CSV columns: order_id, sku/product, quantity, amount, status.
    Refunded rows: status contains 'refund'. Missing amount -> unavailable."""
    lines = [l for l in csv_text.splitlines() if not l.startswith("#")]
    rows = list(csv.DictReader(io.StringIO("\n".join(lines))))
    if not rows: raise ValueError("no order rows")
    fields = rows[0].keys()
    if "amount" not in fields:
        return {"value": None, "available": False,
                "reason": "no amount column in supplied CSV"}
    orders, revenue, refunded, units = set(), 0.0, 0, 0
    by_product = defaultdict(float); qty = Counter()
    for r in rows:
        amt = float(r["amount"]); q = int(float(r.get("quantity") or 1))
        sku = r.get("sku") or r.get("product") or "unknown"
        if "refund" in str(r.get("status", "")).lower():
            refunded += 1; continue
        orders.add(r.get("order_id")); revenue += amt; units += q
        by_product[sku] += amt; qty[sku] += q
    top = sorted(by_product.items(), key=lambda kv: -kv[1])[:5]
    return {"rows": len(rows), "orders": len(orders),
            "revenue": round(revenue, 2),
            "aov": round(revenue / len(orders), 2) if orders else None,
            "units_sold": units,
            "top_products": [{"sku": s, "revenue": round(v, 2), "units": qty[s]}
                             for s, v in top],
            "refund_rows": refunded,
            "refund_rate_pct": round(100 * refunded / len(rows), 2)}

LISTING_CHECKS = ["title", "description", "images", "price", "sku",
                  "shipping_info", "return_policy", "keywords", "category",
                  "dimensions"]

def listing_quality(listing):
    present, missing = [], []
    for c in LISTING_CHECKS:
        v = listing.get(c)
        ok = bool(v) and (len(v) >= 3 if c == "images" and isinstance(v, (list, int))
                          else True)
        (present if ok else missing).append(c)
    return {"score_pct": round(100 * len(present) / len(LISTING_CHECKS), 2),
            "present": present, "missing_or_weak": missing,
            "note": "checklist completeness only - not a sales/ranking prediction"}
