"""CLI: python3 -m profitloss <command> [file] [options]

JSON on stdout, except `report` (Markdown by default). Exit codes:
0 ok (unavailable figures are reported, not errors), 2 usage/input error.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .breakdown import breakdown
from .breakeven import break_even
from .compare import compare_periods
from .ingest import IngestError, load_dataset
from .report import analyze, render_markdown
from .statement import build_statement, parse_category_map

EXAMPLES = Path(__file__).resolve().parent.parent / "examples"


def _demo() -> dict:
    ds = load_dataset(EXAMPLES / "synthetic_transactions.csv")
    stmt = build_statement(ds)
    s = stmt["statement"]
    cmp_ = compare_periods(ds)
    bd = breakdown(ds, by="product")
    be = break_even(ds=ds)
    cash = build_statement(ds, basis="cash")
    accrual = build_statement(ds, basis="accrual")
    return {
        "demo": True,
        "data_label": "SYNTHETIC SAMPLE DATA - generated example, not "
                      "Erik's or any real business's records",
        "file": "examples/synthetic_transactions.csv",
        "rows": ds.row_count,
        "coverage": ds.coverage(),
        "statement_all_periods": stmt,
        "headline": {
            "revenue": s["revenue"]["total"], "cogs": s["cogs"]["total"],
            "gross_profit": s["gross_profit"],
            "gross_margin_pct": s["gross_margin_pct"],
            "opex": s["opex"]["total"],
            "operating_profit": s["operating_profit"],
            "operating_margin_pct": s["operating_margin_pct"],
            "other_income": s["other_income"]["total"],
            "other_expense": s["other_expense"]["total"],
            "net_profit": s["net_profit"],
            "net_margin_pct": s["net_margin_pct"],
        },
        "comparison_last_two_months": cmp_,
        "breakdown_by_product": bd,
        "break_even_derived": be,
        "basis_views": {
            "cash_net_profit": (cash["statement"]["net_profit"]
                                if cash["available"] else cash),
            "cash_rows": (cash["selection"]["rows_included"]
                          if cash["available"] else None),
            "accrual_net_profit": (accrual["statement"]["net_profit"]
                                   if accrual["available"] else accrual),
            "accrual_rows": (accrual["selection"]["rows_included"]
                             if accrual["available"] else None),
            "note": "Basis views include only rows tagged that basis in "
                    "the synthetic timing field; they are partial views "
                    "by construction, not conversions.",
        },
    }


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="profitloss",
                                description="Profit & loss analysis over "
                                            "CSV/JSON transactions.")
    sub = p.add_subparsers(dest="cmd", required=True)

    def add(name, help_text, file_required=True):
        sp = sub.add_parser(name, help=help_text)
        sp.add_argument("file", nargs=None if file_required else "?",
                        help="CSV or JSON transaction file")
        sp.add_argument("--map", default=None,
                        help="explicit column mapping, e.g. "
                             "amount=total_usd,category=kind,date=when")
        sp.add_argument("--category-map", default=None,
                        help="category label mapping, e.g. "
                             "'Rent=opex,Sales=revenue'")
        sp.add_argument("--basis", choices=["all", "cash", "accrual"],
                        default="all",
                        help="timing view (cash/accrual need a timing "
                             "field; default all rows)")
        sp.add_argument("--expenses-negative", action="store_true",
                        help="ledger stores expenses as negative numbers")
        return sp

    sp = add("build", "P&L statement with gross/operating/net margins")
    sp.add_argument("--period", default=None,
                    help="YYYY-MM, YYYY-Qn or YYYY (default all)")
    sp = add("compare", "period comparison + variance drivers")
    sp.add_argument("--a", default=None, help="base period (default: "
                    "second-latest observed month)")
    sp.add_argument("--b", default=None, help="comparison period (default: "
                    "latest observed month)")
    sp = add("breakdown", "per-product/per-channel P&L")
    sp.add_argument("--by", choices=["product", "channel"],
                    default="product")
    sp.add_argument("--period", default=None)
    sp = add("breakeven", "break-even units + revenue (explicit inputs, "
             "or derived from the file)", file_required=False)
    sp.add_argument("--price", type=float, default=None,
                    help="price per unit")
    sp.add_argument("--variable-cost", type=float, default=None,
                    help="variable cost per unit")
    sp.add_argument("--fixed-costs", type=float, default=None)
    sp.add_argument("--period", default=None)
    sp = add("report", "full report as Markdown or JSON")
    sp.add_argument("--period", default=None)
    sp.add_argument("--format", choices=["markdown", "json"],
                    default="markdown")
    sp.add_argument("--out", default=None, help="write report to this file")
    sub.add_parser("demo", help="run on the labeled synthetic example data")

    args = p.parse_args(argv)
    try:
        if args.cmd == "demo":
            print(json.dumps(_demo(), indent=2, default=str))
            return 0
        overrides = parse_category_map(args.category_map)
        kwargs = dict(basis=args.basis, category_overrides=overrides,
                      expenses_negative=args.expenses_negative)
        ds = (load_dataset(args.file, map_override=args.map)
              if args.file else None)
        if args.cmd == "breakeven":
            if ds is None and (args.price is None
                               or args.variable_cost is None
                               or args.fixed_costs is None):
                print("error: breakeven without a file needs --price, "
                      "--variable-cost and --fixed-costs", file=sys.stderr)
                return 2
            out = break_even(price=args.price,
                             variable_cost=args.variable_cost,
                             fixed_costs=args.fixed_costs, ds=ds,
                             period=args.period, **kwargs)
        elif args.cmd == "build":
            out = build_statement(ds, period=args.period, **kwargs)
        elif args.cmd == "compare":
            out = compare_periods(ds, period_a=args.a, period_b=args.b,
                                  **kwargs)
        elif args.cmd == "breakdown":
            out = breakdown(ds, by=args.by, period=args.period, **kwargs)
        elif args.cmd == "report":
            report = analyze(ds, period=args.period, **kwargs)
            text = (json.dumps(report, indent=2, default=str)
                    if args.format == "json" else render_markdown(report))
            if args.out:
                Path(args.out).write_text(text, encoding="utf-8")
                print(json.dumps({"written": args.out,
                                  "format": args.format}))
            else:
                print(text)
            return 0
        else:  # pragma: no cover - argparse restricts choices
            p.error(f"unknown command {args.cmd}")
        print(json.dumps(out, indent=2, default=str))
        return 0
    except (IngestError, ValueError, OSError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
