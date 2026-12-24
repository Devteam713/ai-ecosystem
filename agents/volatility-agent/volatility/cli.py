"""CLI: python3 -m volatility <command> [file] [options]

JSON on stdout, except `report` (Markdown by default). Exit codes:
0 ok (unavailable metrics are reported, not errors), 2 usage/input error.
Paper/education only: no orders, no broker, no profit promises.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .forecast import ewma_forecast
from .indicators import atr, implied_vs_realized, vol_regime
from .ingest import IngestError, load_dataset
from .realized import realized_volatility, rolling_volatility
from .report import analyze, render_markdown
from .sizing import vol_target_size

EXAMPLES = Path(__file__).resolve().parent.parent / "examples"


def _demo() -> dict:
    ds = load_dataset(EXAMPLES / "synthetic_ohlcv.csv")
    result = analyze(ds, target_vol=0.10, portfolio_value=10000.0)
    return {
        "demo": True,
        "data_label": "SYNTHETIC SAMPLE DATA - generated example bars, "
                      "not Erik's or any real instrument's data",
        "file": "examples/synthetic_ohlcv.csv",
        "coverage": result["coverage"],
        "realized_full_sample": result["realized_full_sample"],
        "realized_recent_window": result["realized_recent_window"],
        "rolling": result["rolling"],
        "regime": result["regime"],
        "atr": result["atr"],
        "implied_vs_realized": result["implied_vs_realized"],
        "ewma_forecast": result["ewma_forecast"],
        "vol_target_sizing_paper": result["vol_target_sizing_paper"],
        "disclaimer": result["disclaimer"],
    }


def _iv_from_args(args) -> float | None:
    if getattr(args, "iv", None) is not None and \
            getattr(args, "iv_pct", None) is not None:
        raise ValueError("pass only one of --iv and --iv-pct")
    if getattr(args, "iv_pct", None) is not None:
        return args.iv_pct / 100.0
    return getattr(args, "iv", None)


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(
        prog="volatility",
        description="Volatility analytics over supplied OHLCV CSV "
                    "(paper/education).")
    sub = p.add_subparsers(dest="cmd", required=True)

    def add(name, help_text):
        sp = sub.add_parser(name, help=help_text)
        sp.add_argument("file", help="OHLCV CSV (or JSON) file")
        sp.add_argument("--map", default=None,
                        help="explicit mapping, e.g. close=last_px,date=when")
        sp.add_argument("--periods-per-year", type=float, default=252.0,
                        help="annualization factor (252 trading days; "
                             "365 for calendar/crypto bars)")
        return sp

    def add_window(sp, default=20):
        sp.add_argument("--window", type=int, default=default,
                        help="rolling/recent window in returns (default 20)")

    def add_iv(sp):
        sp.add_argument("--iv", type=float, default=None,
                        help="implied vol as decimal, e.g. 0.25")
        sp.add_argument("--iv-pct", type=float, default=None,
                        help="implied vol as percent, e.g. 25")

    def add_sizing(sp):
        sp.add_argument("--target-vol", type=float, default=None,
                        help="target annualized vol, decimal e.g. 0.10")
        sp.add_argument("--portfolio", type=float, default=None,
                        help="paper portfolio value")
        sp.add_argument("--max-weight", type=float, default=1.0,
                        help="weight cap (default 1.0 = no leverage)")

    sp = add("analyze", "coverage + realized + rolling + regime + ATR + "
                        "spread + EWMA forecast (+ paper sizing)")
    add_window(sp); add_iv(sp); add_sizing(sp)
    sp.add_argument("--atr-period", type=int, default=14)
    sp.add_argument("--lambda", dest="lam", type=float, default=0.94)
    sp.add_argument("--horizon", type=int, default=5)

    sp = add("realized", "close-to-close / Parkinson / Garman-Klass")
    sp.add_argument("--window", type=int, default=None,
                    help="last N returns/bars (default: full sample)")
    sp = add("rolling", "rolling vol + percentile rank of latest")
    add_window(sp)
    sp = add("regime", "vol regime from percentile rank vs own history")
    add_window(sp)
    sp = add("atr", "Wilder ATR")
    sp.add_argument("--period", type=int, default=14)
    sp = add("spread", "implied vs realized (IV must be supplied)")
    add_window(sp); add_iv(sp)
    sp = add("size", "vol-target position sizing (paper only)")
    add_window(sp)
    sp.add_argument("--target-vol", type=float, required=True)
    sp.add_argument("--portfolio", type=float, required=True)
    sp.add_argument("--max-weight", type=float, default=1.0)
    sp.add_argument("--vol-source", choices=["rolling", "ewma", "full"],
                    default="rolling")
    sp.add_argument("--lambda", dest="lam", type=float, default=0.94)
    sp = add("forecast", "EWMA (GARCH-lite) vol forecast, model estimate")
    sp.add_argument("--lambda", dest="lam", type=float, default=0.94)
    sp.add_argument("--horizon", type=int, default=5)
    sp = add("report", "full report as Markdown or JSON")
    add_window(sp); add_iv(sp); add_sizing(sp)
    sp.add_argument("--atr-period", type=int, default=14)
    sp.add_argument("--lambda", dest="lam", type=float, default=0.94)
    sp.add_argument("--horizon", type=int, default=5)
    sp.add_argument("--format", choices=["markdown", "json"],
                    default="markdown")
    sp.add_argument("--out", default=None, help="write report to this file")
    sub.add_parser("demo", help="run on the labeled synthetic example data")

    args = p.parse_args(argv)
    try:
        if args.cmd == "demo":
            print(json.dumps(_demo(), indent=2, default=str))
            return 0
        ds = load_dataset(args.file, map_override=args.map)
        ppy = args.periods_per_year
        if args.cmd == "analyze":
            out = analyze(ds, window=args.window, atr_period=args.atr_period,
                          iv=_iv_from_args(args), lam=args.lam,
                          horizon=args.horizon, periods_per_year=ppy,
                          target_vol=args.target_vol,
                          portfolio_value=args.portfolio,
                          max_weight=args.max_weight)
        elif args.cmd == "realized":
            out = {"coverage": ds.coverage(),
                   **realized_volatility(ds, ppy, window=args.window)}
        elif args.cmd == "rolling":
            out = rolling_volatility(ds, args.window, ppy)
        elif args.cmd == "regime":
            out = vol_regime(ds, args.window, ppy)
        elif args.cmd == "atr":
            out = atr(ds, args.period)
        elif args.cmd == "spread":
            out = implied_vs_realized(ds, iv=_iv_from_args(args),
                                      window=args.window,
                                      periods_per_year=ppy)
        elif args.cmd == "size":
            out = vol_target_size(ds, args.target_vol, args.portfolio,
                                  max_weight=args.max_weight,
                                  vol_source=args.vol_source,
                                  window=args.window, lam=args.lam,
                                  periods_per_year=ppy)
        elif args.cmd == "forecast":
            out = ewma_forecast(ds, lam=args.lam, horizon=args.horizon,
                                periods_per_year=ppy)
        elif args.cmd == "report":
            report = analyze(ds, window=args.window,
                             atr_period=args.atr_period,
                             iv=_iv_from_args(args), lam=args.lam,
                             horizon=args.horizon, periods_per_year=ppy,
                             target_vol=args.target_vol,
                             portfolio_value=args.portfolio,
                             max_weight=args.max_weight)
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
