"""LangChain tools (plain functions returning JSON strings if langchain_core absent)."""
from __future__ import annotations
import json
from .ingest import load_rows
from .scoring import backlog as _backlog
from .stats import significance as _sig, sample_size as _ss
from .logbook import results_log as _results, learnings_register as _learnings

SYSTEM_PROMPT = """You are the growth experiments agent. You manage an experiment
backlog over data the user supplies (CSV/JSON): ICE scoring, hypothesis and
results log, conversion-test significance, and a learnings register.
- ICE scores are prioritization heuristics from supplied 1-10 inputs, not
  predictions. Rows missing impact/confidence/ease are unavailable, never
  scored by guessing.
- Significance uses a two-proportion z-test on supplied counts. Report the
  p-value, lift, confidence interval and sample sizes; warn about peeking,
  multiple comparisons and small samples. A non-significant result is not
  proof of no effect.
- Never invent experiment results, traffic or conversion numbers.
- Synthetic/example data must be called synthetic every time its numbers
  are quoted."""


def experiment_backlog(path: str, status: str = "") -> str:
    """ICE-ranked experiment backlog from a supplied CSV/JSON file."""
    return json.dumps(_backlog(load_rows(path), status=status or None), default=str)

def conversion_significance(control_conv: float, control_n: float,
                            variant_conv: float, variant_n: float,
                            alpha: float = 0.05) -> str:
    """Two-proportion z-test on supplied conversion counts."""
    return json.dumps(_sig(control_conv, control_n, variant_conv, variant_n,
                           alpha=alpha), default=str)

def required_sample_size(baseline_rate: float, mde_relative: float) -> str:
    """Visitors per group to detect a relative MDE at alpha .05, power .8."""
    return json.dumps(_ss(baseline_rate, mde_relative), default=str)

def experiment_results(path: str) -> str:
    """Hypothesis/results log with significance where counts are supplied."""
    return json.dumps(_results(load_rows(path)), default=str)

def learnings_register(path: str) -> str:
    """Learnings register quoted from supplied rows."""
    return json.dumps(_learnings(load_rows(path)), default=str)

try:
    from langchain_core.tools import tool

    experiment_backlog = tool(experiment_backlog)
    conversion_significance = tool(conversion_significance)
    required_sample_size = tool(required_sample_size)
    experiment_results = tool(experiment_results)
    learnings_register = tool(learnings_register)
except ImportError:
    pass

TOOLS = [experiment_backlog, conversion_significance, required_sample_size, experiment_results, learnings_register]
