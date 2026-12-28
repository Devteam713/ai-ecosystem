"""CLI: python3 -m pricing <demo|analyze|add|list|quote|scenario|approve-discount|report>

JSON on stdout except `report` (Markdown by default). Exit 0 ok, 2
usage/input error. Store is a JSON file you own (--store, default
pricing-store.json); `demo` reads the labeled synthetic example and
writes nothing. Elasticity output is a labeled model estimate; discounts
need a named approver and are never applied to billing here.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .core import (PricingError, add_competitor, add_discount, add_plan,
                   analyze_pricing_file,
                   approve_discount, competitor_register, discount_view,
                   elasticity_scenario, empty_store, load_store, quote,
                   record_price_change, save_store)
from .report import build_report, render_markdown

EXAMPLES = Path(__file__).resolve().parent.parent / "examples"
DEFAULT_STORE = "pricing-store.json"
DEMO_SCENARIO = dict(current_price=79, proposed_price=89, current_units=200,
                     elasticity=-0.8,
                     assumptions=["SYNTHETIC elasticity -0.8 for demo only",
                                  "no churn/mix/seasonality modeled"])


def _load_or_empty(path):
    return load_store(path) if Path(path).exists() else empty_store()


def main(argv=None) -> int:
    p = argparse.ArgumentParser(
        prog="pricing",
        description="Tiers/usage/bundles, elasticity model estimates, "
                    "competitor register, discount approval gate, "
                    "price change log.")
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("demo", help="run on labeled synthetic sample data")
    sp = sub.add_parser(
        "analyze",
        help="validate + summarize a supplied pricing JSON file "
             "(read-only; fail-closed on missing/empty/secret-"
             "shaped input)")
    sp.add_argument("path", help="pricing JSON file to analyze")
    for name in ("list", "report"):
        sp = sub.add_parser(name)
        sp.add_argument("--store", default=DEFAULT_STORE)
        sp.add_argument("--own-plan", default=None,
                        help="plan id to compare competitors against")
        if name == "report":
            sp.add_argument("--format", choices=["markdown", "json"],
                            default="markdown")
            sp.add_argument("--out", default=None)
    sp = sub.add_parser("quote")
    sp.add_argument("plan_id")
    sp.add_argument("--store", default=DEFAULT_STORE)
    sp.add_argument("--units", type=float, default=None)
    sp = sub.add_parser("scenario", help="elasticity model estimate")
    sp.add_argument("--current-price", type=float, required=True)
    sp.add_argument("--proposed-price", type=float, required=True)
    sp.add_argument("--current-units", type=float, default=None)
    sp.add_argument("--elasticity", type=float, default=None,
                    help="supplied elasticity, e.g. -0.8 (never defaulted)")
    sp.add_argument("--assumption", action="append", default=[],
                    help="explicit assumption (repeatable, at least one "
                         "required)")
    sp = sub.add_parser("approve-discount")
    sp.add_argument("discount_id")
    sp.add_argument("--store", default=DEFAULT_STORE)
    sp.add_argument("--approver", required=True, help="named human approver")
    sp.add_argument("--decision", choices=["approved", "rejected"],
                    default="approved")

    sp = sub.add_parser("add",
                        help="add plan|competitor|discount|price-change")
    sp.add_argument("kind", choices=["plan", "competitor", "discount",
                                     "price-change"])
    sp.add_argument("--store", default=DEFAULT_STORE)
    sp.add_argument("--name", default=None)
    sp.add_argument("--model", default="tier")
    sp.add_argument("--price", type=float, default=None)
    sp.add_argument("--included-units", type=float, default=None)
    sp.add_argument("--overage-per-unit", type=float, default=None)
    sp.add_argument("--component", action="append", default=[],
                    help="bundle component plan id (repeatable)")
    sp.add_argument("--bundle-discount-pct", type=float, default=None)
    sp.add_argument("--competitor", default=None)
    sp.add_argument("--plan-id", default=None)
    sp.add_argument("--period", default="month")
    sp.add_argument("--source", default=None)
    sp.add_argument("--as-of", default=None)
    sp.add_argument("--pct", type=float, default=None)
    sp.add_argument("--customer", default=None)
    sp.add_argument("--reason", default=None)
    sp.add_argument("--new-price", type=float, default=None)
    sp.add_argument("--approver", default=None,
                    help="named human approver (price-change)")
    sp.add_argument("--effective-date", default=None)

    args = p.parse_args(argv)
    try:
        if args.cmd == "demo":
            store = load_store(EXAMPLES / "synthetic_pricing.json")
            report = build_report(
                store, own_plan_id="PLAN-2",
                scenario=elasticity_scenario(**DEMO_SCENARIO))
            print(json.dumps({"demo": True, **report}, indent=2,
                             default=str))
            return 0
        if args.cmd == "analyze":
            print(json.dumps(analyze_pricing_file(args.path),
                             indent=2, default=str))
            return 0
        if args.cmd == "scenario":
            print(json.dumps(elasticity_scenario(
                args.current_price, args.proposed_price, args.current_units,
                args.elasticity, args.assumption), indent=2))
            return 0
        if args.cmd == "add":
            store = _load_or_empty(args.store)
            if args.kind == "plan":
                out = add_plan(store, args.name, model=args.model,
                               price=args.price,
                               included_units=args.included_units,
                               overage_per_unit=args.overage_per_unit,
                               components=args.component,
                               bundle_discount_pct=args.bundle_discount_pct)
            elif args.kind == "competitor":
                out = add_competitor(store, args.competitor, args.name,
                                     price=args.price, period=args.period,
                                     source=args.source, as_of=args.as_of)
            elif args.kind == "discount":
                out = discount_view(store, add_discount(
                    store, args.plan_id, args.pct, customer=args.customer,
                    reason=args.reason))
            else:
                out = record_price_change(
                    store, args.plan_id, args.new_price, args.approver,
                    effective_date=args.effective_date, reason=args.reason)
            save_store(args.store, store)
            print(json.dumps({"added": out, "store": args.store}, indent=2))
            return 0
        if args.cmd == "approve-discount":
            store = load_store(args.store)
            out = discount_view(store, approve_discount(
                store, args.discount_id, args.approver,
                decision=args.decision))
            save_store(args.store, store)
            print(json.dumps({"discount": out, "store": args.store},
                             indent=2))
            return 0
        store = load_store(args.store)
        if args.cmd == "list":
            print(json.dumps(
                {"data_label": store.get("label"),
                 "plans": store["plans"],
                 "competitors": competitor_register(
                     store, own_plan_id=args.own_plan),
                 "discounts": [discount_view(store, d)
                               for d in store["discounts"]],
                 "price_changes": store["price_changes"]},
                indent=2, default=str))
        elif args.cmd == "quote":
            print(json.dumps(quote(store, args.plan_id, units=args.units),
                             indent=2))
        elif args.cmd == "report":
            report = build_report(store, own_plan_id=args.own_plan)
            text = (json.dumps(report, indent=2, default=str)
                    if args.format == "json" else render_markdown(report))
            if args.out:
                Path(args.out).write_text(text, encoding="utf-8")
                print(json.dumps({"written": args.out,
                                  "format": args.format}))
            else:
                print(text, end="" if text.endswith("\n") else "\n")
        return 0
    except (PricingError, ValueError, OSError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
