"""CLI: python3 -m cfofinance <command> [file] [options]

JSON on stdout, except `report` (Markdown by default). Exit codes:
0 ok (unavailable figures are reported in-band, not errors),
2 usage/input error with a clean `error: ...` on stderr.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .alerts import alerts
from .forecast import forecast_13_week, parse_one_offs
from .ingest import IngestError, load_dataset
from .report import analyze, render_markdown
from .runway import burn_and_runway
from .statements import balance_sheet, cash_flow, profit_and_loss
from .unit_economics import break_even, unit_economics
from .variance import budget_variance

EXAMPLES = Path(__file__).resolve().parent.parent / "examples"


def _demo() -> dict:
    ds = load_dataset(EXAMPLES / "synthetic_financials.csv")
    result = analyze(ds)
    return {
        "demo": True,
        "data_label": "SYNTHETIC SAMPLE DATA - generated example, not "
                      "Erik's or any real company's records",
        "file": "examples/synthetic_financials.csv",
        "coverage": result["coverage"],
        "pnl_totals": result["profit_and_loss"]["totals"],
        "pnl_latest_period": result["profit_and_loss"]["periods"][-1],
        "balance_sheet": result["balance_sheet"],
        "cash_flow_totals": result["cash_flow"]["totals"],
        "burn_and_runway": result["burn_and_runway"],
        "budget_variance_totals": result["budget_variance"].get("totals"),
        "unit_economics": result["unit_economics"],
        "break_even": result["break_even"],
        "forecast_13_week": result["forecast_13_week"],
        "alerts": result["alerts"],
    }


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(
        prog="cfofinance",
        description="Corporate CFO finance over CSV/JSON financials "
                    "(P&L, balance sheet, cash flow, runway, variance, "
                    "unit economics, break-even, 13-week forecast).")
    sub = p.add_subparsers(dest="cmd", required=True)

    def add(name, help_text, file=True):
        sp = sub.add_parser(name, help=help_text)
        if file:
            sp.add_argument("file", help="CSV or JSON financials file")
        sp.add_argument("--window", type=int, default=3,
                        help="trailing months for burn/forecast (default 3)")
        sp.add_argument("--assume-zero-optional", action="store_true",
                        help="treat absent depreciation/interest/tax/"
                             "other_income as 0 for net income "
                             "(assumption is stated in output)")
        return sp

    sp = add("analyze", "coverage + statements + runway + variance + "
                        "unit economics + break-even + forecast + alerts")
    sp.add_argument("--budget", default=None,
                    help="separate budget file (same shape)")
    add("statements", "P&L + balance sheet + cash flow")
    add("runway", "burn rate + runway by basis")
    sp = add("variance", "budget vs actual")
    sp.add_argument("--budget", default=None)
    add("unit-economics", "per-unit, CAC, LTV (when inputs exist)")
    add("break-even", "break-even units/revenue (needs fixed_costs)")
    sp = add("forecast13", "13-week rolling cash forecast (estimate)")
    sp.add_argument("--starting-cash", type=float, default=None)
    sp.add_argument("--weekly-inflow", type=float, default=None)
    sp.add_argument("--weekly-outflow", type=float, default=None)
    sp.add_argument("--inflow-growth-pct", type=float, default=0.0,
                    help="weekly inflow growth %%")
    sp.add_argument("--outflow-growth-pct", type=float, default=0.0,
                    help="weekly outflow growth %%")
    sp.add_argument("--one-off", default=None,
                    help="one-offs as week:amount,week:amount "
                         "(e.g. 4:-5000,9:20000)")
    sp = add("alerts", "low runway, margin compression, liquidity, "
                       "variance and other alerts")
    sp.add_argument("--runway-warn-months", type=float, default=12.0)
    sp.add_argument("--runway-critical-months", type=float, default=6.0)
    sp.add_argument("--margin-drop-pp", type=float, default=3.0)
    sp.add_argument("--variance-warn-pct", type=float, default=10.0)
    sp = add("report", "full report as Markdown or JSON")
    sp.add_argument("--budget", default=None)
    sp.add_argument("--format", choices=["markdown", "json"],
                    default="markdown")
    sp.add_argument("--out", default=None, help="write report to this file")
    sub.add_parser("demo", help="run on the labeled synthetic example data")

    args = p.parse_args(argv)
    try:
        if args.cmd == "demo":
            print(json.dumps(_demo(), indent=2, default=str))
            return 0
        ds = load_dataset(args.file)
        budget_ds = load_dataset(args.budget) \
            if getattr(args, "budget", None) else None
        az = args.assume_zero_optional
        if args.cmd == "analyze":
            out = analyze(ds, budget_ds, window=args.window,
                          assume_zero_optional=az)
        elif args.cmd == "statements":
            out = {"coverage": ds.coverage(),
                   "profit_and_loss": profit_and_loss(ds, az),
                   "balance_sheet": balance_sheet(ds),
                   "cash_flow": cash_flow(ds)}
        elif args.cmd == "runway":
            out = burn_and_runway(ds, window=args.window,
                                  assume_zero_optional=az)
        elif args.cmd == "variance":
            out = budget_variance(ds, budget_ds)
        elif args.cmd == "unit-economics":
            out = unit_economics(ds)
        elif args.cmd == "break-even":
            out = break_even(ds)
        elif args.cmd == "forecast13":
            out = forecast_13_week(
                ds, starting_cash=args.starting_cash,
                weekly_inflow=args.weekly_inflow,
                weekly_outflow=args.weekly_outflow,
                inflow_growth_pct=args.inflow_growth_pct,
                outflow_growth_pct=args.outflow_growth_pct,
                one_offs=parse_one_offs(args.one_off),
                window=args.window)
        elif args.cmd == "alerts":
            out = alerts(ds, runway_warn_months=args.runway_warn_months,
                         runway_critical_months=args.runway_critical_months,
                         margin_drop_pp=args.margin_drop_pp,
                         variance_warn_pct=args.variance_warn_pct,
                         window=args.window, assume_zero_optional=az)
        elif args.cmd == "report":
            report = analyze(ds, budget_ds, window=args.window,
                             assume_zero_optional=az)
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
