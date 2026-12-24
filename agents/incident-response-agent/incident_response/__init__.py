"""Incident Response Agent: defensive IR case management for authorized
systems only. Phases/timeline, SHA-256 hash-chained evidence register,
containment checklist runs, comms log, post-incident review + lessons
export, MTTD/MTTC/MTTR, Markdown case reports. Stdlib only; records
operator-supplied data, acts on nothing."""
from .cases import (PHASES, SEVERITIES, add_case, add_comms,
                    add_timeline_entry, aggregate_metrics, case_metrics,
                    case_summary, create_case, get_case, transition)
from .checklist import DEFAULT_CONTAINMENT_CHECKLIST, run_checklist
from .evidence import add_evidence, verify_chain
from .io_utils import InputError
from .review import export_lessons, render_case_report, set_review

__version__ = "1.0.0"
__all__ = ["PHASES", "SEVERITIES", "InputError", "create_case", "add_case",
           "get_case", "transition", "add_timeline_entry", "add_comms",
           "case_metrics", "case_summary", "aggregate_metrics",
           "add_evidence", "verify_chain",
           "DEFAULT_CONTAINMENT_CHECKLIST", "run_checklist",
           "set_review", "export_lessons", "render_case_report"]
