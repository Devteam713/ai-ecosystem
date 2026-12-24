"""Labeled synthetic multi-agent demo. Runs in a temp home; touches no
real agent data. Shows adaptation within bounds (including a clamp),
a drift degradation flag, lesson extraction with dedupe, and
before/after numbers — all on invented feedback, labeled as such."""
from __future__ import annotations

import tempfile
from datetime import datetime, timedelta, timezone

from .adaptation import adapt, define_param
from .curriculum import add_task, complete_task, due_tasks
from .drift import detect_drift
from .experience import log_experience
from .fleet import fleet_status, register_agent
from .lessons import extract_lessons, read_lessons
from .reports import training_report

_BASE = datetime(2026, 1, 1, tzinfo=timezone.utc)


def _ts(day: int) -> str:
    return (_BASE + timedelta(days=day)).isoformat(timespec="seconds")


def run_demo() -> dict:
    with tempfile.TemporaryDirectory(prefix="learncore-demo-") as home:
        # --- support-agent: starts failing, feedback improves -----------
        register_agent(home, "support-agent", "examples/support-agent (synthetic)")
        define_param(home, "support-agent", "verbosity", 0.5, 0.0, 1.0, 0.2,
                     direction=-1)
        # Near its max on purpose: positive feedback must clamp, not exceed.
        define_param(home, "support-agent", "cite_sources_weight", 0.95,
                     0.0, 1.0, 0.2, kind="rule")
        support_runs = [
            ("answer refund question", "fail", -0.8,
             "gave wrong refund window"),
            ("answer refund question", "fail", -0.7,
             "gave wrong refund window again"),
            ("answer shipping question", "partial", -0.2, "slow"),
            ("answer refund question", "partial", 0.1, "mostly right"),
            ("answer shipping question", "success", 0.7, ""),
            ("answer refund question", "success", 0.9, ""),
            ("answer warranty question", "success", 0.8, ""),
            ("answer refund question", "success", 1.0, ""),
        ]
        for i, (task, outcome, fb, notes) in enumerate(support_runs):
            log_experience(home, "support-agent", task, outcome, fb, notes,
                           metrics={"latency_s": 2.0 + i * 0.1},
                           timestamp=_ts(i))
        lessons = extract_lessons(home, "support-agent")
        support_adapt = adapt(home, "support-agent", window=4,
                              reason="demo: adapt on last 4 (synthetic)")

        # --- research-agent: was good, degrades -> drift flag ------------
        register_agent(home, "research-agent",
                       "examples/research-agent (synthetic)")
        define_param(home, "research-agent", "search_depth", 3.0, 1.0, 5.0,
                     0.5)
        research_fb = [0.9, 0.8, 0.7, 0.8, 0.9, -0.6, -0.8, -0.7, -0.9, -0.8]
        for i, fb in enumerate(research_fb):
            log_experience(home, "research-agent", "summarize sources",
                           "success" if fb > 0 else "fail", fb,
                           "missed key source" if fb < 0 else "",
                           timestamp=_ts(i))
        research_lessons = extract_lessons(home, "research-agent")
        research_drift = detect_drift(home, "research-agent", window=5)
        research_adapt = adapt(home, "research-agent", window=5,
                               reason="demo: adapt on degrading window "
                                      "(synthetic)")

        # --- curriculum: spaced repetition-lite --------------------------
        task = add_task(home, "support-agent", "refund-policy quiz",
                        suite="demo-suite", due=_ts(0))
        completed = complete_task(home, "support-agent", task["id"],
                                  "success", completed_at=_ts(8))

        return {
            "demo": True,
            "data_label": "SYNTHETIC SAMPLE DATA - invented agents and "
                          "feedback, not Erik's or any real agent's records",
            "mechanism": "feedback-driven bounded parameter adaptation; "
                         "NOT ML/neural training",
            "support_agent": {
                "lessons_extracted": {
                    "created": len(lessons["created"]),
                    "merged_into_existing": len(
                        lessons["merged_into_existing"]),
                    "lessons": read_lessons(home, "support-agent")},
                "adaptation": support_adapt,
                "report": training_report(home, "support-agent"),
                "curriculum": {"task": completed,
                               "due_now": len(due_tasks(
                                   home, "support-agent", as_of=_ts(8)))},
            },
            "research_agent": {
                "lessons_created": len(research_lessons["created"]),
                "lessons_merged": len(
                    research_lessons["merged_into_existing"]),
                "drift": research_drift,
                "adaptation": research_adapt,
                "report": training_report(home, "research-agent"),
            },
            "fleet": fleet_status(home),
        }
