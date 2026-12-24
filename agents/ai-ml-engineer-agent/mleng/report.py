"""Assemble the full registry report + Markdown rendering."""
from __future__ import annotations

from .deploy import deployment_gate
from .drift import drift_report
from .evals import compare_evals, eval_runs
from .experiments import experiment_log
from .models import model_registry


def analyze(reg) -> dict:
    metrics = sorted({m for r in reg.eval_runs
                      for m in (r.get("metrics") or {})
                      if isinstance((r.get("metrics") or {}).get(m),
                                    (int, float))})
    return {
        "coverage": reg.coverage(),
        "models": model_registry(reg),
        "eval_runs": eval_runs(reg),
        "eval_comparisons": {m: compare_evals(reg, m) for m in metrics},
        "experiments": experiment_log(reg),
        "deployment_gate": deployment_gate(reg),
        "drift": drift_report(reg),
    }


def _section(title: str, body: dict, lines: list[str]) -> None:
    lines.append(f"\n## {title}")
    if not body.get("available"):
        lines.append(f"Unavailable: {body.get('reason')}")
        return
    for key, value in body.items():
        if key in ("available", "note") or isinstance(value, (list, dict)):
            continue
        lines.append(f"- {key}: {value}")
    if body.get("note"):
        lines.append(f"- note: {body['note']}")


def render_markdown(report: dict) -> str:
    cov = report["coverage"]
    lines = ["# AI/ML Engineer Agent - model registry report"]
    if cov.get("synthetic_sample"):
        lines.append("\n**SYNTHETIC SAMPLE DATA** - generated example, "
                     "not real model records.")
    lines.append(f"\nCoverage: counts={cov['counts']} "
                 f"missing_sections={cov['sections_missing']}")
    lines.append("Records only - no training, eval execution, or "
                 "deployment was performed or is claimed.")
    _section("Models", report["models"], lines)
    _section("Eval runs", report["eval_runs"], lines)
    lines.append("\n## Eval comparisons (best run per metric)")
    if report["eval_comparisons"]:
        for metric, comp in report["eval_comparisons"].items():
            if comp.get("available") and comp.get("best_run"):
                b = comp["best_run"]
                lines.append(f"- {metric} ({comp['direction']} better): "
                             f"best {b['id']} = {b['value']}")
            elif comp.get("available"):
                lines.append(f"- {metric}: ranking unavailable - "
                             f"{comp.get('reason')}")
            else:
                lines.append(f"- {metric}: unavailable - "
                             f"{comp.get('reason')}")
    else:
        lines.append("Unavailable: no numeric eval metrics recorded")
    _section("Experiments", report["experiments"], lines)
    _section("Deployment gate", report["deployment_gate"], lines)
    drift = report["drift"]
    lines.append("\n## Drift (PSI, supplied distributions)")
    if drift.get("available"):
        for f in drift["features"]:
            if f.get("available"):
                lines.append(f"- {f['feature']}: PSI {f['psi']} "
                             f"({f['band']}), mean_shift "
                             f"{f['mean_shift']}")
            else:
                lines.append(f"- {f['feature']}: unavailable - "
                             f"{f['reason']}")
    else:
        lines.append(f"Unavailable: {drift.get('reason')}")
    return "\n".join(lines) + "\n"
