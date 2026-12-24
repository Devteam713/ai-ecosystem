"""Sustainability/ESG agent. Stdlib only. Estimates, user-supplied factors."""
from .core import (DISCLOSURE_TOPICS, disclosure_checklist,
                   emissions_inventory, full_report, goals_progress,
                   load_esg, render_markdown, resource_tracking)
__version__ = "1.0.0"
__all__ = ["DISCLOSURE_TOPICS", "disclosure_checklist",
           "emissions_inventory", "full_report", "goals_progress",
           "load_esg", "render_markdown", "resource_tracking"]
