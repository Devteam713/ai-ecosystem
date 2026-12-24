"""Walk-forward validation and parameter sweep with overfit warnings.

Both exist to fight the main way backtests lie: parameters tuned on the
same data they're judged on. In-sample winners are reported next to their
out-of-sample results, with the degradation named, never hidden.
"""
from __future__ import annotations

import itertools

from .engine import Result, run_backtest
from .ingest import Bar
from .metrics import compute_metrics
from .strategies import StrategyError, make_signals

OBJECTIVES = {
    "sharpe": "sharpe_ratio",
    "sortino": "sortino_ratio",
    "total_return": "total_return_pct",
    "profit_factor": "profit_factor",
    "max_drawdown": "max_drawdown_pct",   # higher (less negative) is better
}
MAX_COMBOS = 500


def _objective_value(metrics: dict, objective: str) -> float | None:
    if objective not in OBJECTIVES:
        raise StrategyError(
            f"unknown objective {objective!r}; valid: "
            f"{', '.join(sorted(OBJECTIVES))}")
    entry = metrics[OBJECTIVES[objective]]
    return entry["value"] if entry["available"] else None


def run_segment(bars: list[Bar], signals: list[int], start: int, end: int,
                engine_kwargs: dict, metrics_kwargs: dict
                ) -> tuple[Result, dict]:
    """Backtest bars[start:end]; signals come from the full series so
    indicator warmup uses only past bars, and the pre-segment signal can
    position the segment's first bar."""
    result = run_backtest(
        bars[start:end], signals[start:end],
        initial_signal=signals[start - 1] if start > 0 else None,
        **engine_kwargs)
    return result, compute_metrics(result, **metrics_kwargs)


def expand_grid(grid: dict) -> list[dict]:
    if not isinstance(grid, dict) or not grid:
        raise StrategyError("parameter grid must be a non-empty object "
                            "like {\"fast\": [5, 10], \"slow\": [20, 30]}")
    names = sorted(grid)
    value_lists = []
    for name in names:
        values = grid[name]
        if not isinstance(values, list) or not values:
            raise StrategyError(f"grid[{name!r}] must be a non-empty list")
        value_lists.append(values)
    combos = [dict(zip(names, combo))
              for combo in itertools.product(*value_lists)]
    if len(combos) > MAX_COMBOS:
        raise StrategyError(
            f"grid expands to {len(combos)} combinations; cap is "
            f"{MAX_COMBOS}. Narrow the grid - and note that trying more "
            f"combinations raises overfitting risk, it does not reduce it.")
    return combos


def _headline(metrics: dict) -> dict:
    keys = ("total_return_pct", "sharpe_ratio", "sortino_ratio",
            "max_drawdown_pct", "win_rate_pct", "profit_factor",
            "closed_trades", "final_equity")
    return {k: metrics[k] for k in keys}


def walk_forward(bars: list[Bar], strategy: str, params: dict | None = None,
                 rule: dict | None = None, folds: int = 4,
                 grid: dict | None = None, objective: str = "sharpe",
                 engine_kwargs: dict | None = None,
                 metrics_kwargs: dict | None = None) -> dict:
    """Anchored expanding walk-forward: fold i trains on segments [0..i]
    and is tested on segment i+1. With a grid, parameters are chosen on
    the train slice only, then judged untouched on the test slice.
    Without a grid, fixed parameters are judged per test slice."""
    engine_kwargs = engine_kwargs or {}
    metrics_kwargs = metrics_kwargs or {}
    if folds < 1:
        raise StrategyError("folds must be >= 1")
    if grid and strategy == "custom":
        raise StrategyError("grid optimization is for built-in strategies; "
                            "custom rules are evaluated as written")
    segment = len(bars) // (folds + 1)
    if segment < 10:
        raise StrategyError(
            f"{len(bars)} bars is too few for {folds} folds "
            f"(segment would be {segment} bars; need >= 10). "
            f"Supply more history or fewer folds.")
    combos = expand_grid(grid) if grid else [params or {}]

    fold_rows = []
    oos_returns, oos_sharpes = [], []
    for i in range(folds):
        train_end = segment * (i + 1)
        test_end = len(bars) if i == folds - 1 else segment * (i + 2)
        best = None
        for combo in combos:
            try:
                signals, resolved = make_signals(bars, strategy, combo,
                                                 rule)
            except StrategyError:
                if grid:
                    continue  # e.g. fast>=slow combos are skipped, counted
                raise
            _, train_metrics = run_segment(bars, signals, 0, train_end,
                                           engine_kwargs, metrics_kwargs)
            score = _objective_value(train_metrics, objective)
            rank = score if score is not None else float("-inf")
            if best is None or rank > best[0]:
                best = (rank, combo, resolved, signals, train_metrics)
        if best is None:
            raise StrategyError("no valid parameter combination in grid "
                                "for this strategy")
        _, chosen, resolved, signals, train_metrics = best
        _, test_metrics = run_segment(bars, signals, train_end, test_end,
                                      engine_kwargs, metrics_kwargs)
        test_return = test_metrics["total_return_pct"]["value"]
        oos_returns.append(test_return)
        sharpe = test_metrics["sharpe_ratio"]
        if sharpe["available"]:
            oos_sharpes.append(sharpe["value"])
        fold_rows.append({
            "fold": i + 1,
            "train_range": [bars[0].date.isoformat(),
                            bars[train_end - 1].date.isoformat()],
            "test_range": [bars[train_end].date.isoformat(),
                           bars[test_end - 1].date.isoformat()],
            "chosen_params": resolved,
            "train_metrics": _headline(train_metrics),
            "test_metrics": _headline(test_metrics),
        })

    compounded = 1.0
    for r in oos_returns:
        compounded *= 1 + r / 100
    return {
        "method": "anchored expanding walk-forward; parameters chosen on "
                  "train slice only" if grid else
                  "anchored expanding walk-forward; fixed parameters",
        "folds": folds,
        "objective": objective if grid else None,
        "combinations_tried_per_fold": len(combos) if grid else 1,
        "fold_results": fold_rows,
        "out_of_sample_summary": {
            "compounded_test_return_pct": round((compounded - 1) * 100, 6),
            "positive_test_folds": sum(1 for r in oos_returns if r > 0),
            "total_test_folds": folds,
            "mean_test_sharpe": (
                {"value": round(sum(oos_sharpes) / len(oos_sharpes), 6),
                 "available": True, "folds_included": len(oos_sharpes)}
                if oos_sharpes else
                {"value": None, "available": False,
                 "reason": "Sharpe unavailable in every test fold"}),
            "note": "Each test fold starts flat with fresh cash; the "
                    "compounded figure chains fold returns, it is not a "
                    "single continuous account.",
        },
        "warning": "Walk-forward reduces, but does not eliminate, "
                   "overfitting: choosing the strategy, grid, objective "
                   "or fold count after seeing results reintroduces it. "
                   "Past simulation does not predict future results.",
    }


def _ranks(values: list[float]) -> list[float]:
    order = sorted(range(len(values)), key=lambda i: values[i])
    ranks = [0.0] * len(values)
    i = 0
    while i < len(order):
        j = i
        while j + 1 < len(order) and values[order[j + 1]] == values[order[i]]:
            j += 1
        for k in range(i, j + 1):
            ranks[order[k]] = (i + j) / 2 + 1
        i = j + 1
    return ranks


def _spearman(xs: list[float], ys: list[float]) -> float | None:
    if len(xs) < 3:
        return None
    rx, ry = _ranks(xs), _ranks(ys)
    mx, my = sum(rx) / len(rx), sum(ry) / len(ry)
    num = sum((a - mx) * (b - my) for a, b in zip(rx, ry))
    den = (sum((a - mx) ** 2 for a in rx)
           * sum((b - my) ** 2 for b in ry)) ** 0.5
    return num / den if den else None


def parameter_sweep(bars: list[Bar], strategy: str, grid: dict,
                    train_ratio: float = 0.7, objective: str = "sharpe",
                    engine_kwargs: dict | None = None,
                    metrics_kwargs: dict | None = None) -> dict:
    """Every grid combination scored in-sample (first train_ratio) and
    out-of-sample (the rest), ranked by in-sample objective, with an
    explicit overfit warning comparing the winner across the split."""
    engine_kwargs = engine_kwargs or {}
    metrics_kwargs = metrics_kwargs or {}
    if strategy == "custom":
        raise StrategyError("sweep is for built-in strategies; custom "
                            "rules carry their parameters in the rule JSON")
    if not 0.1 <= train_ratio <= 0.95:
        raise StrategyError("train_ratio must be in [0.1, 0.95]")
    split = int(len(bars) * train_ratio)
    if split < 10 or len(bars) - split < 10:
        raise StrategyError(
            f"{len(bars)} bars too few to split at {train_ratio}; both "
            f"sides need >= 10 bars")
    combos = expand_grid(grid)
    rows, skipped = [], 0
    for combo in combos:
        try:
            signals, resolved = make_signals(bars, strategy, combo)
        except StrategyError:
            skipped += 1
            continue
        _, is_metrics = run_segment(bars, signals, 0, split,
                                    engine_kwargs, metrics_kwargs)
        _, oos_metrics = run_segment(bars, signals, split, len(bars),
                                     engine_kwargs, metrics_kwargs)
        rows.append({
            "params": resolved,
            "in_sample": _headline(is_metrics),
            "out_of_sample": _headline(oos_metrics),
            "_is_score": _objective_value(is_metrics, objective),
            "_oos_score": _objective_value(oos_metrics, objective),
        })
    if not rows:
        raise StrategyError("no valid parameter combination in grid "
                            "for this strategy")
    rows.sort(key=lambda r: (r["_is_score"] is not None,
                             r["_is_score"] or float("-inf")),
              reverse=True)
    best = rows[0]
    warnings = []
    is_ret = best["in_sample"]["total_return_pct"]["value"]
    oos_ret = best["out_of_sample"]["total_return_pct"]["value"]
    if is_ret > 0 and oos_ret <= 0:
        warnings.append(
            f"OVERFIT WARNING: best in-sample combination returned "
            f"{is_ret:.2f}% in-sample but {oos_ret:.2f}% out-of-sample. "
            f"The in-sample winner did not generalize on this split.")
    if best["_is_score"] and best["_oos_score"] is not None \
            and best["_is_score"] > 0 \
            and best["_oos_score"] < 0.5 * best["_is_score"]:
        warnings.append(
            f"OVERFIT WARNING: winner's {objective} fell from "
            f"{best['_is_score']:.4f} in-sample to "
            f"{best['_oos_score']:.4f} out-of-sample (>50% degradation).")
    pairs = [(r["_is_score"], r["_oos_score"]) for r in rows
             if r["_is_score"] is not None and r["_oos_score"] is not None]
    rho = _spearman([p[0] for p in pairs], [p[1] for p in pairs])
    if rho is not None and rho < 0.3 and len(pairs) >= 5:
        warnings.append(
            f"OVERFIT WARNING: in-sample vs out-of-sample {objective} "
            f"rank correlation is {rho:.2f} across {len(pairs)} "
            f"combinations - in-sample ranking barely predicts "
            f"out-of-sample ranking here.")
    if len(rows) >= 20:
        warnings.append(
            f"Multiple-testing note: {len(rows)} combinations were tried; "
            f"the best of {len(rows)} in-sample results is expected to "
            f"look good by chance alone. Judge by out-of-sample / "
            f"walk-forward results, not the in-sample winner.")
    if not warnings:
        warnings.append(
            "No overfit flag triggered on this split - that is not proof "
            "of robustness. One split is one sample; walk-forward and "
            "fresh data are stronger tests.")
    for row in rows:
        row["in_sample_objective"] = row.pop("_is_score")
        row["out_of_sample_objective"] = row.pop("_oos_score")
    return {
        "strategy": strategy,
        "objective": objective,
        "train_ratio": train_ratio,
        "split_date": bars[split].date.isoformat(),
        "in_sample_range": [bars[0].date.isoformat(),
                            bars[split - 1].date.isoformat()],
        "out_of_sample_range": [bars[split].date.isoformat(),
                                bars[-1].date.isoformat()],
        "combinations_tried": len(rows),
        "combinations_skipped_invalid": skipped,
        "rank_correlation_is_vs_oos": (
            {"value": round(rho, 6), "available": True,
             "combinations_included": len(pairs)} if rho is not None else
            {"value": None, "available": False,
             "reason": "needs >= 3 combinations with the objective "
                       "available on both sides"}),
        "overfit_warnings": warnings,
        "results_ranked_by_in_sample": rows,
        "note": "Ranked by in-sample objective deliberately, so the "
                "in-vs-out degradation of the 'winner' is visible. "
                "Past simulation does not predict future results.",
    }
