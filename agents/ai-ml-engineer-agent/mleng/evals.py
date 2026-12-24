"""Eval run tracking + comparison: metric deltas and best run.

Best-run direction comes from a known-metric table (accuracy/f1/auc...
higher is better; loss/rmse/mae... lower is better) or an explicit
direction argument. An unknown metric's best run is unavailable, never
guessed. Comparisons across different dataset_refs are flagged, not
silently treated as apples-to-apples.
"""
from __future__ import annotations

from .registry import numeric_metrics, unavailable

HIGHER_BETTER = {"accuracy", "acc", "f1", "f1_score", "precision",
                 "recall", "auc", "roc_auc", "pr_auc", "bleu", "rouge",
                 "r2", "r_squared", "exact_match", "pass_rate",
                 "throughput"}
LOWER_BETTER = {"loss", "val_loss", "rmse", "mae", "mse", "perplexity",
                "ppl", "error_rate", "latency", "latency_ms",
                "latency_p95_ms", "wer", "cer", "log_loss", "brier"}


def metric_direction(metric: str, override: str | None = None):
    if override in ("higher", "lower"):
        return override
    key = metric.strip().lower()
    if key in HIGHER_BETTER:
        return "higher"
    if key in LOWER_BETTER:
        return "lower"
    return None


def eval_runs(reg, model: str | None = None) -> dict:
    if not reg.eval_runs:
        return unavailable("no 'eval_runs' section records in registry")
    recs = reg.eval_runs
    if model:
        recs = [r for r in recs if r.get("model") == model]
        if not recs:
            return unavailable(f"no eval runs for model '{model}'")
    rows, incomplete = [], []
    for r in recs:
        metrics = numeric_metrics(r)
        missing = [f for f in ("id", "model", "dataset_ref")
                   if not r.get(f)]
        if not metrics:
            missing.append("metrics")
        if missing:
            incomplete.append({"id": r.get("id"),
                               "missing_fields": missing})
        rows.append({"id": r.get("id"), "model": r.get("model"),
                     "version": r.get("version"),
                     "dataset_ref": r.get("dataset_ref"),
                     "metrics": metrics, "at": r.get("at"),
                     "notes": r.get("notes")})
    return {"available": True, "model_filter": model, "count": len(rows),
            "runs": rows, "incomplete_records": incomplete,
            "note": "eval results as supplied; no eval was executed"}


def compare_evals(reg, metric: str, model: str | None = None,
                  direction: str | None = None) -> dict:
    if not reg.eval_runs:
        return unavailable("no 'eval_runs' section records in registry")
    recs = [r for r in reg.eval_runs
            if model is None or r.get("model") == model]
    scored, unscored = [], []
    for r in recs:
        metrics = numeric_metrics(r)
        entry = {"id": r.get("id"), "model": r.get("model"),
                 "version": r.get("version"),
                 "dataset_ref": r.get("dataset_ref"),
                 "value": metrics.get(metric)}
        (scored if entry["value"] is not None else unscored).append(entry)
    if not scored:
        return unavailable(
            f"no eval runs carry metric '{metric}'"
            + (f" for model '{model}'" if model else ""))
    direction = metric_direction(metric, direction)
    datasets = sorted({str(s["dataset_ref"]) for s in scored})
    result = {
        "available": True,
        "metric": metric,
        "model_filter": model,
        "direction": direction,
        "runs_compared": len(scored),
        "runs_without_metric": [s["id"] for s in unscored],
        "dataset_refs": datasets,
        "cross_dataset_warning": (
            "runs span multiple dataset_refs - deltas are not "
            "apples-to-apples" if len(datasets) > 1 else None),
        "values": sorted(scored, key=lambda s: s["value"],
                         reverse=(direction != "lower")),
    }
    if direction is None:
        result["best_run"] = None
        result["deltas_vs_best"] = None
        result["reason"] = (f"direction for metric '{metric}' is unknown "
                            "(not in the known higher/lower table); "
                            "pass direction='higher'|'lower' to rank")
        return result
    best = (max if direction == "higher" else min)(
        scored, key=lambda s: s["value"])
    result["best_run"] = best
    result["deltas_vs_best"] = [
        {"id": s["id"], "value": s["value"],
         "delta_vs_best": round(s["value"] - best["value"], 6)}
        for s in result["values"]]
    return result
