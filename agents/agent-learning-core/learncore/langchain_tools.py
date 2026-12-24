"""LangChain tools over the same modules (plain functions returning JSON
strings if langchain_core is absent, same pattern as Project Memory)."""
from __future__ import annotations

import json

from .adaptation import adapt as _adapt
from .drift import detect_drift as _drift
from .experience import log_experience as _log, record_feedback as _feedback
from .fleet import fleet_status as _fleet
from .lessons import extract_lessons as _extract, read_lessons
from .reports import training_report as _report
from .store import resolve_home

SYSTEM_PROMPT = """You are an agent using the Agent Learning Core (learncore).
- This is feedback-driven adaptation, NOT machine learning and NOT neural
  training. Never claim a model was trained, fine-tuned, or that the agent
  "learned" in the ML sense. Say what actually happened: experiences were
  logged, template lessons extracted, bounded parameters nudged by
  direction*step*mean_feedback and clamped to their bounds.
- Adaptation is only as good as the feedback recorded. Quote the window,
  experience count, and mean feedback behind any parameter change, and
  cite the audit trail. A before/after report has no control group and
  does not prove adaptation caused a change.
- Lessons are template-extracted from failed/low-feedback experiences;
  their fix/guardrail text is a review prompt, not a diagnosed root cause.
- Drift flags compare a recent window to the baseline before it; small
  samples are insufficient_data - report that instead of a trend.
- Synthetic/demo data must be called synthetic every time its numbers
  are quoted; never present demo numbers as a real agent's results.
- Parameters never move outside their declared bounds. If a change was
  clamped, say so."""


def _home(home: str):
    return resolve_home(home or None)


def log_experience(agent: str, task: str, outcome: str, feedback: float,
                   notes: str = "", home: str = "") -> str:
    """Append an experience. outcome: success|fail|partial, feedback -1..1."""
    return json.dumps(_log(_home(home), agent, task, outcome,
                           feedback=feedback, notes=notes), default=str)


def record_feedback(agent: str, score: float, experience_id: str = "",
                    notes: str = "", home: str = "") -> str:
    """Rate an experience (-1..1); empty experience_id rates the latest."""
    return json.dumps(_feedback(_home(home), agent, score,
                                experience_id=experience_id or None,
                                notes=notes), default=str)


def get_lessons(agent: str, extract: bool = False, home: str = "") -> str:
    """List lessons, optionally extracting new ones from failures first."""
    if extract:
        return json.dumps(_extract(_home(home), agent), default=str)
    return json.dumps({"agent": agent,
                       "lessons": read_lessons(_home(home), agent)},
                      default=str)


def adapt_agent(agent: str, window: int = 20, home: str = "") -> str:
    """One bounded adaptation pass over defined params/rule weights."""
    return json.dumps(_adapt(_home(home), agent, window=window), default=str)


def check_drift(agent: str, window: int = 10, home: str = "") -> str:
    """Recent-vs-baseline drift check (degradation/improvement/stable)."""
    return json.dumps(_drift(_home(home), agent, window=window), default=str)


def training_report(agent: str, home: str = "") -> str:
    """Before/after metrics: success rate, mean feedback, lessons, params."""
    return json.dumps(_report(_home(home), agent), default=str)


def fleet_status(home: str = "") -> str:
    """Learning metrics aggregated across all registered/known agents."""
    return json.dumps(_fleet(_home(home)), default=str)


try:
    from langchain_core.tools import tool

    log_experience = tool(log_experience)
    record_feedback = tool(record_feedback)
    get_lessons = tool(get_lessons)
    adapt_agent = tool(adapt_agent)
    check_drift = tool(check_drift)
    training_report = tool(training_report)
    fleet_status = tool(fleet_status)
except ImportError:
    pass

TOOLS = [log_experience, record_feedback, get_lessons, adapt_agent,
         check_drift, training_report, fleet_status]
