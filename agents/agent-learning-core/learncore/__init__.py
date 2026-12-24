"""Agent Learning Core: feedback-driven adaptation for agents.

Experience log, template lesson extraction, bounded parameter/rule-weight
adaptation with an audit trail, drift detection, before/after reports,
a practice curriculum, and a fleet registry. Stdlib only.

Honest label: this is NOT machine learning and NOT neural training. It is
recorded feedback turning bounded knobs by a stated rule, plus bookkeeping
that makes the turning auditable.
"""
from .adaptation import adapt, define_param, read_audit, read_params
from .curriculum import add_task, complete_task, due_tasks, read_curriculum
from .drift import detect_drift
from .experience import log_experience, read_experiences, record_feedback
from .fleet import fleet_status, read_fleet, register_agent
from .lessons import add_lesson, extract_lessons, read_lessons
from .reports import render_markdown, training_report
from .store import LearnCoreError

__version__ = "1.0.0"
__all__ = [
    "LearnCoreError", "log_experience", "record_feedback", "read_experiences",
    "add_lesson", "extract_lessons", "read_lessons",
    "define_param", "adapt", "read_params", "read_audit",
    "detect_drift", "training_report", "render_markdown",
    "add_task", "complete_task", "due_tasks", "read_curriculum",
    "register_agent", "read_fleet", "fleet_status",
]
