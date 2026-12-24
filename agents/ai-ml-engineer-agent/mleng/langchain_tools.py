"""LangChain tools over the same modules (plain functions returning JSON
strings if langchain_core is absent, same pattern as the fleet)."""
from __future__ import annotations

import json

from .deploy import deployment_gate as _gate
from .drift import drift_report as _drift
from .evals import compare_evals as _compare
from .evals import eval_runs as _evals
from .experiments import experiment_log as _experiments
from .models import model_registry as _models
from .registry import load_registry
from .report import analyze

SYSTEM_PROMPT = """You are the AI/ML engineer agent. You maintain a registry
of model versions, eval runs, experiments, deployment checklists and
drift distributions that the user supplies as JSON.
- Records only: you never train a model, run an eval, or deploy
  anything, and never claim to. Metrics, dataset refs and distributions
  are as supplied - say so.
- Always cite coverage first: section counts and missing sections. A
  section with no records is unavailable - quote the reason, never
  invent models, metrics, or results.
- Eval comparison: state the metric direction (higher/lower better);
  an unknown metric's best run is unavailable until direction is
  given. Flag cross-dataset comparisons as not apples-to-apples.
- Deployment gate: gate_ready requires every checklist item true AND a
  named approver; it is never an instruction to deploy and no deploy
  is executed by this tool.
- Drift: PSI bands (<0.1 / 0.1-0.25 / >0.25) are convention, not
  proof; state sample sizes and basis (samples vs bin shares).
- Never accept credentials/API keys; secret-shaped input is refused
  un-echoed.
- Synthetic/example data must be called synthetic every time its
  numbers are quoted."""


def analyze_registry(path: str) -> str:
    """Full registry report: coverage, models, evals + comparisons,
    experiments, deployment gate, drift."""
    return json.dumps(analyze(load_registry(path)), default=str)


def model_summary(path: str, name: str = "") -> str:
    """Model registry: versions, metrics, dataset refs, status."""
    return json.dumps(_models(load_registry(path), name=name or None),
                      default=str)


def compare_eval_runs(path: str, metric: str, model: str = "",
                      direction: str = "") -> str:
    """Compare eval runs on a metric: values, deltas vs best, best run.
    direction: 'higher'|'lower' override for unknown metrics."""
    return json.dumps(_compare(load_registry(path), metric,
                               model=model or None,
                               direction=direction or None),
                      default=str)


def experiment_summary(path: str, status: str = "") -> str:
    """Experiment log, optionally filtered by status."""
    return json.dumps(_experiments(load_registry(path),
                                   status=status or None), default=str)


def deployment_gate_check(path: str, model: str = "") -> str:
    """Deployment checklist gate verdicts (named approver required;
    no deploy is executed)."""
    return json.dumps(_gate(load_registry(path), model=model or None),
                      default=str)


def drift_check(path: str, feature: str = "") -> str:
    """PSI + mean-shift drift from supplied distributions."""
    return json.dumps(_drift(load_registry(path),
                             feature=feature or None), default=str)


try:
    from langchain_core.tools import tool

    analyze_registry = tool(analyze_registry)
    model_summary = tool(model_summary)
    compare_eval_runs = tool(compare_eval_runs)
    experiment_summary = tool(experiment_summary)
    deployment_gate_check = tool(deployment_gate_check)
    drift_check = tool(drift_check)
except ImportError:
    pass

TOOLS = [analyze_registry, model_summary, compare_eval_runs,
         experiment_summary, deployment_gate_check, drift_check]
