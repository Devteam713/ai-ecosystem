"""LangChain tools (plain functions if langchain_core absent).
No approve/publish tool; guest PII stays masked."""
from __future__ import annotations
import json
from pathlib import Path
from .core import Store, plan_episode, show_notes

SYSTEM_PROMPT = """You are the podcast agent. You plan episodes, track guests
(PII masked), build extractive show notes from supplied text, and show the
publish checklist. You never publish or upload; published is always false.
- Approval gate: draft -> approved (named approver Erik, checklist complete)
  -> ready_to_publish. Never approve on your own.
- Guest email/phone are masked in every output; never reveal or guess them.
- Show notes are extractive from supplied outline/transcript only; never
  invent summaries, quotes, guests, or claims not in the text.
- Synthetic data must be called synthetic every time its numbers are quoted."""

def episode_plan(title: str, topic: str = "", segments: str = "",
                 target_minutes: float = 30) -> str:
    """Rundown allocation; segments separated by ';;'."""
    secs = [s for s in segments.split(";;") if s.strip()]
    return json.dumps(plan_episode(title, topic, secs, target_minutes), default=str)

def show_notes_from_file(title: str, path: str) -> str:
    """Extractive show notes from a supplied outline/transcript file."""
    return json.dumps(show_notes(title, Path(path).read_text(encoding="utf-8")),
                      default=str)

def guest_tracker(store_path: str) -> str:
    """Read-only guest list, PII masked."""
    return json.dumps(Store(store_path).guest_list(), default=str)

def episode_queue_status(store_path: str) -> str:
    """Read-only episode/publish-checklist status. Cannot approve/publish."""
    return json.dumps(Store(store_path).episode_list(), default=str)

try:
    from langchain_core.tools import tool
    episode_plan = tool(episode_plan)
    show_notes_from_file = tool(show_notes_from_file)
    guest_tracker = tool(guest_tracker)
    episode_queue_status = tool(episode_queue_status)
except ImportError:
    pass
TOOLS = [episode_plan, show_notes_from_file, guest_tracker, episode_queue_status]
