"""CLI: python3 -m bizanalytics <command> [file] [--map field=column,...]

JSON on stdout, except `report` (Markdown by default). Exit codes:
0 ok (unavailable KPIs are reported, not errors), 2 usage/input error.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .anomalies import detect_anomalies
from .forecast import forecast_metric
from .funnel import funnel
from .ingest import IngestError, load_dataset
from .kpis import compute_kpis
from .report import analyze, render_markdown
from .segments import segment_breakdowns

EXAMPLES = Path(__file__).resolve().parent.parent / "examples"


def _demo() -> dict:
    sales = load_dataset(EXAMPLES / "synthetic_sales.csv")
    funnel_ds = load_dataset(EXAMPLES / "synthetic_funnel.csv")
    result = analyze(sales)
    k = result["kpis"]
    return {
        "demo": True,
        "data_label": "SYNTHETIC SAMPLE DATA - generated example, not "
                      "Erik's or any real business's records",
        "sales_file": "examples/synthetic_sales.csv",
        "rows": sales.row_count,
        "coverage": result["coverage"],
        "headline_kpis": {name: k[name] for name in
                          ("total_revenue", "gross_margin_pct",
                           "unique_customers", "mom_growth_pct",
                           "yoy_growth_pct", "cac", "ltv", "ltv_cac_ratio",
                           "churn_rate_pct")},
        "revenue_by_month": k["revenue_by_month"],
        "segments": result["segments"],
        "anomalies": result["anomalies"],
        "forecast": result["forecast"],
        "funnel_on_sales_file": result["funnel"],
        "funnel_example": {"file": "examples/synthetic_funnel.csv",
                           **funnel(funnel_ds)},
    }


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="bizanalytics",
                                description="Business analytics over "
                                            "CSV/JSON exports.")
    sub = p.add_subparsers(dest="cmd", required=True)

    def add(name, help_text):
        sp = sub.add_parser(name, help=help_text)
        sp.add_argument("file", help="CSV or JSON data file")
        sp.add_argument("--map", default=None,
                        help="explicit mapping, e.g. "
                             "amount=total_usd,date=when,customer_id=buyer")
        return sp

    add("analyze", "coverage + KPIs + segments + anomalies + forecast + funnel")
    add("kpis", "KPI summary only")
    sp = add("segments", "segment/cohort breakdowns")
    sp.add_argument("--by", choices=["month", "product", "channel", "cohort"],
                    default=None)
    sp = add("anomalies", "z-score + IQR outliers")
    sp.add_argument("--field", default="amount",
                    choices=["amount", "cost", "quantity", "marketing_spend"])
    sp.add_argument("--z-threshold", type=float, default=2.5)
    sp = add("forecast", "monthly trend + forecast (labeled estimate)")
    sp.add_argument("--metric", default="revenue",
                    choices=["revenue", "cost", "quantity", "marketing_spend"])
    sp.add_argument("--periods", type=int, default=3)
    sp.add_argument("--window", type=int, default=3,
                    help="moving-average window in months")
    add("funnel", "funnel conversion (needs a stage column)")
    sp = add("report", "full report as Markdown or JSON")
    sp.add_argument("--format", choices=["markdown", "json"], default="markdown")
    sp.add_argument("--out", default=None, help="write report to this file")
    sub.add_parser("demo", help="run on the labeled synthetic example data")

    args = p.parse_args(argv)
    try:
        if args.cmd == "demo":
            print(json.dumps(_demo(), indent=2, default=str))
            return 0
        ds = load_dataset(args.file, map_override=args.map)
        if args.cmd == "analyze":
            out = analyze(ds)
        elif args.cmd == "kpis":
            out = compute_kpis(ds)
        elif args.cmd == "segments":
            out = segment_breakdowns(ds, by=args.by)
        elif args.cmd == "anomalies":
            out = detect_anomalies(ds, field=args.field,
                                   z_threshold=args.z_threshold)
        elif args.cmd == "forecast":
            out = forecast_metric(ds, metric=args.metric,
                                  periods=args.periods, window=args.window)
        elif args.cmd == "funnel":
            out = funnel(ds)
        elif args.cmd == "report":
            report = analyze(ds)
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
