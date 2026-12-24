"""CLI: python3 -m backtesting <command> [file] [options]

JSON on stdout, except `report` (Markdown by default). Exit codes:
0 ok (unavailable metrics are reported in-band, not errors),
2 usage/input error with a clean `error: ...` on stderr.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .analysis import parameter_sweep, walk_forward
from .ingest import IngestError, load_dataset
from .report import DISCLAIMER, full_backtest, render_markdown
from .strategies import StrategyError, list_strategies

EXAMPLES = Path(__file__).resolve().parent.parent / "examples"
STRATEGIES = ["sma_crossover", "rsi_mean_reversion", "breakout", "custom"]


def _parse_params(text: str | None) -> dict:
    """--params fast=5,slow=20  or  --params '{"fast": 5}'"""
    if not text:
        return {}
    text = text.strip()
    if text.startswith("{"):
        try:
            parsed = json.loads(text)
        except json.JSONDecodeError as e:
            raise StrategyError(f"invalid --params JSON: {e}") from e
        if not isinstance(parsed, dict):
            raise StrategyError("--params JSON must be an object")
        return parsed
    out = {}
    for part in text.split(","):
        if "=" not in part:
            raise StrategyError(
                f"bad --params entry {part!r}; expected name=value")
        name, raw = (x.strip() for x in part.split("=", 1))
        try:
            out[name] = int(raw)
        except ValueError:
            try:
                out[name] = float(raw)
            except ValueError:
                raise StrategyError(
                    f"--params {name}={raw!r} is not a number") from None
    return out


def _parse_grid(args) -> dict | None:
    """--grid '{"fast":[5,10]}' or repeated --param fast=5,10,20."""
    grid: dict = {}
    if getattr(args, "grid", None):
        try:
            parsed = json.loads(args.grid)
        except json.JSONDecodeError as e:
            raise StrategyError(f"invalid --grid JSON: {e}") from e
        if not isinstance(parsed, dict):
            raise StrategyError("--grid JSON must be an object")
        grid.update(parsed)
    for entry in getattr(args, "param", None) or []:
        if "=" not in entry:
            raise StrategyError(
                f"bad --param {entry!r}; expected name=v1,v2,v3")
        name, raw = entry.split("=", 1)
        values = []
        for piece in raw.split(","):
            piece = piece.strip()
            try:
                values.append(int(piece))
            except ValueError:
                try:
                    values.append(float(piece))
                except ValueError:
                    raise StrategyError(
                        f"--param {name}: {piece!r} is not a number"
                    ) from None
        grid[name.strip()] = values
    return grid or None


def _load_rule(args) -> dict | None:
    if not getattr(args, "rule", None):
        return None
    path = Path(args.rule)
    if not path.is_file():
        raise StrategyError(f"rule file not found: {args.rule}")
    try:
        rule = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as e:
        raise StrategyError(f"invalid rule JSON in {args.rule}: {e}") from e
    if not isinstance(rule, dict):
        raise StrategyError("rule JSON must be an object")
    return rule


def _engine_kwargs(args) -> dict:
    return {"initial_cash": args.cash, "fee_bps": args.fee_bps,
            "slippage_bps": args.slippage_bps,
            "position_fraction": args.position_fraction,
            "close_at_end": not args.no_close_at_end}


def _metrics_kwargs(args) -> dict:
    return {"bars_per_year": args.bars_per_year,
            "risk_free_rate_annual": args.risk_free_rate}


def _demo() -> dict:
    ds = load_dataset(EXAMPLES / "synthetic_ohlcv.csv")
    runs = {}
    for strategy, params in (
            ("sma_crossover", {"fast": 10, "slow": 30}),
            ("rsi_mean_reversion", {"period": 14, "oversold": 30,
                                    "exit_level": 55}),
            ("breakout", {"lookback": 20, "exit_lookback": 10})):
        report = full_backtest(ds, strategy, params,
                               include_equity_curve=False)
        runs[strategy] = {
            "params": report["params"],
            "metrics": report["metrics"],
            "benchmark_buy_and_hold": report["benchmark_buy_and_hold"],
            "trades": len(report["trade_log"]),
            "trade_log": report["trade_log"],
            "equity_curve_points": report["equity_curve_points"],
            "equity_curve_last": report["equity_curve_last"],
        }
    rule = json.loads((EXAMPLES / "custom_rule.json").read_text(
        encoding="utf-8"))
    custom = full_backtest(ds, "custom", rule=rule,
                           include_equity_curve=False)
    runs["custom"] = {"params": custom["params"],
                      "metrics": custom["metrics"],
                      "trades": len(custom["trade_log"])}
    sweep = parameter_sweep(
        ds.bars, "sma_crossover",
        {"fast": [5, 10, 15, 20], "slow": [30, 50, 80]},
        train_ratio=0.7, objective="sharpe")
    wf = walk_forward(ds.bars, "sma_crossover", folds=4,
                      grid={"fast": [5, 10, 15], "slow": [30, 50]},
                      objective="sharpe")
    return {
        "demo": True,
        "data_label": "SYNTHETIC SAMPLE DATA - generated example (seed "
                      "42), NOT real market data and NOT Erik's trades",
        "file": "examples/synthetic_ohlcv.csv",
        "coverage": ds.coverage(),
        "strategies": runs,
        "sweep_example": {
            "combinations_tried": sweep["combinations_tried"],
            "split_date": sweep["split_date"],
            "overfit_warnings": sweep["overfit_warnings"],
            "best_in_sample": sweep["results_ranked_by_in_sample"][0],
        },
        "walk_forward_example": {
            "folds": wf["folds"],
            "chosen_params_per_fold": [f["chosen_params"]
                                       for f in wf["fold_results"]],
            "out_of_sample_summary": wf["out_of_sample_summary"],
        },
        "disclaimer": DISCLAIMER,
    }


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(
        prog="backtesting",
        description="Backtest strategies on OHLCV CSV you supply. "
                    "Paper/education only; no live data, no orders.")
    sub = p.add_subparsers(dest="cmd", required=True)

    def add(name, help_text, file=True):
        sp = sub.add_parser(name, help=help_text)
        if file:
            sp.add_argument("file", help="OHLCV CSV (or JSON) file")
            sp.add_argument("--map", default=None,
                            help="explicit mapping, e.g. "
                                 "close=last_price,date=when")
        sp.add_argument("--strategy", default="sma_crossover",
                        choices=STRATEGIES)
        sp.add_argument("--params", default=None,
                        help="fast=5,slow=20 or JSON object")
        sp.add_argument("--rule", default=None,
                        help="custom rule JSON file (strategy=custom)")
        sp.add_argument("--cash", type=float, default=10_000.0)
        sp.add_argument("--fee-bps", type=float, default=10.0,
                        help="fee per side, basis points of notional")
        sp.add_argument("--slippage-bps", type=float, default=5.0,
                        help="adverse slippage per side, basis points")
        sp.add_argument("--position-fraction", type=float, default=1.0,
                        help="share of equity deployed, (0,1], no leverage")
        sp.add_argument("--bars-per-year", type=int, default=252,
                        help="annualization basis (252 daily, 52 weekly...)")
        sp.add_argument("--risk-free-rate", type=float, default=0.0,
                        help="annual risk-free rate as a fraction, e.g. 0.04")
        sp.add_argument("--no-close-at-end", action="store_true",
                        help="leave an open position marked to market "
                             "instead of liquidating at the final close")
        return sp

    sp = add("backtest", "single strategy backtest (JSON)")
    sp.add_argument("--no-equity-curve", action="store_true")
    sp = add("report", "backtest report as Markdown or JSON")
    sp.add_argument("--format", choices=["markdown", "json"],
                    default="markdown")
    sp.add_argument("--out", default=None, help="write report to this file")
    sp = add("walkforward", "anchored expanding walk-forward validation")
    sp.add_argument("--folds", type=int, default=4)
    sp.add_argument("--grid", default=None,
                    help='JSON grid, e.g. {"fast":[5,10],"slow":[30,50]}; '
                         "when given, params are chosen on train only")
    sp.add_argument("--param", action="append", default=None,
                    help="grid axis, repeatable: --param fast=5,10,20")
    sp.add_argument("--objective", default="sharpe",
                    choices=["sharpe", "sortino", "total_return",
                             "profit_factor", "max_drawdown"])
    sp = add("sweep", "parameter sweep with in/out-of-sample overfit warning")
    sp.add_argument("--grid", default=None,
                    help='JSON grid, e.g. {"fast":[5,10],"slow":[30,50]}')
    sp.add_argument("--param", action="append", default=None,
                    help="grid axis, repeatable: --param fast=5,10,20")
    sp.add_argument("--train-ratio", type=float, default=0.7)
    sp.add_argument("--objective", default="sharpe",
                    choices=["sharpe", "sortino", "total_return",
                             "profit_factor", "max_drawdown"])
    sub.add_parser("strategies", help="list built-in strategies + params")
    sub.add_parser("demo", help="run on the labeled synthetic example data")

    args = p.parse_args(argv)
    try:
        if args.cmd == "demo":
            print(json.dumps(_demo(), indent=2, default=str))
            return 0
        if args.cmd == "strategies":
            print(json.dumps(list_strategies(), indent=2))
            return 0
        ds = load_dataset(args.file, map_override=args.map)
        params = _parse_params(args.params)
        rule = _load_rule(args)
        if args.strategy == "custom" and rule is None:
            raise StrategyError("strategy 'custom' needs --rule file.json")
        if args.cmd in ("backtest", "report"):
            report = full_backtest(
                ds, args.strategy, params, rule,
                engine_kwargs=_engine_kwargs(args),
                metrics_kwargs=_metrics_kwargs(args),
                include_equity_curve=not getattr(
                    args, "no_equity_curve", False))
            if args.cmd == "backtest":
                print(json.dumps(report, indent=2, default=str))
            else:
                text = (json.dumps(report, indent=2, default=str)
                        if args.format == "json"
                        else render_markdown(report))
                if args.out:
                    Path(args.out).write_text(text, encoding="utf-8")
                    print(json.dumps({"written": args.out,
                                      "format": args.format}))
                else:
                    print(text)
            return 0
        if args.cmd == "walkforward":
            out = walk_forward(
                ds.bars, args.strategy, params, rule, folds=args.folds,
                grid=_parse_grid(args), objective=args.objective,
                engine_kwargs=_engine_kwargs(args),
                metrics_kwargs=_metrics_kwargs(args))
            out = {"coverage": ds.coverage(), "strategy": args.strategy,
                   **out, "disclaimer": DISCLAIMER}
        elif args.cmd == "sweep":
            grid = _parse_grid(args)
            if not grid:
                raise StrategyError(
                    "sweep needs a grid: --param fast=5,10,20 "
                    "--param slow=30,50 or --grid '{...}'")
            out = parameter_sweep(
                ds.bars, args.strategy, grid,
                train_ratio=args.train_ratio, objective=args.objective,
                engine_kwargs=_engine_kwargs(args),
                metrics_kwargs=_metrics_kwargs(args))
            out = {"coverage": ds.coverage(), **out,
                   "disclaimer": DISCLAIMER}
        print(json.dumps(out, indent=2, default=str))
        return 0
    except (IngestError, StrategyError, ValueError, OSError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
