"""LangChain tools (plain JSON-string functions if langchain_core absent)."""
from __future__ import annotations
import json
from .store import goal_progress, load_entries, streaks, trends
SYSTEM_PROMPT = """You are the health & wellness TRACKING agent. You log and summarise
habits, workouts and sleep that the user supplies: 7/30-day averages,
streaks, and goal progress percentages. Tracking only.
- NO medical advice, diagnosis, treatment, risk assessment or
  interpretation of whether a value is healthy/unhealthy - ever. Report
  the numbers the user logged; health questions go to a clinician.
- No invented entries. A metric with no logged values is unavailable -
  say so; missing days are not zeros unless the user logged a zero.
- Synthetic data must be called synthetic. Never send/share health data
  anywhere without Erik's explicit approval naming the exact recipient."""

def wellness_trends(path: str) -> str:
    """7/30-day averages from the user's log. Tracking only, no advice."""
    return json.dumps(trends(load_entries(path)["entries"]))

def habit_streak(path: str, habit: str) -> str:
    """Current/longest streak for one logged habit."""
    return json.dumps(streaks(load_entries(path)["entries"], habit))

def goal_status(path: str, metric: str, target: float) -> str:
    """30-day total vs target as progress %. No judgement/interpretation."""
    return json.dumps(goal_progress(load_entries(path)["entries"], metric, target))
try:
    from langchain_core.tools import tool
    wellness_trends = tool(wellness_trends); habit_streak = tool(habit_streak)
    goal_status = tool(goal_status)
except ImportError:
    pass
TOOLS = [wellness_trends, habit_streak, goal_status]
