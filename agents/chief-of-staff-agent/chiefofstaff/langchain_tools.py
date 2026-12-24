"""LangChain tools over the same modules (plain functions returning JSON
strings if langchain_core is absent, same pattern as the other agents)."""
from __future__ import annotations

import json

from .briefing import briefing_pack as _briefing
from .decisions import decision_log
from .delegations import delegation_tracker
from .meetings import meeting_prep as _meeting_prep
from .priorities import priorities_board
from .review import weekly_review as _weekly_review
from .store import load_workspace, resolve_as_of

SYSTEM_PROMPT = """You are the chief of staff agent. You work only from local
files the user supplies: a workspace JSON (goals, projects, decisions,
follow-ups, delegations), meeting notes, and other agents' report files.
- Always cite coverage first: section counts, missing sections, and the
  as-of date. A missing section, owner, deadline or agenda is unavailable
  - say so with the reason, never invent it.
- Priorities use Eisenhower quadrants; state whether urgency/importance
  was explicit or derived, and never rank an item the tool left unranked.
- Overdue and due-soon flags are computed against the as-of date; quote
  that date. A follow-up or delegation with no owner/due date is a gap
  to flag, not a detail to fill in.
- Meeting briefs and briefing packs are extractive: only repeat what the
  supplied notes/reports say. Do not add attendees, decisions or findings.
- Synthetic/example data must be called synthetic every time its numbers
  are quoted; never present sample numbers as the user's real operation.
- You do not send messages, book meetings, or change any external system;
  you prepare briefs and trackers from local files only."""


def _ws(path, as_of):
    ws = load_workspace(path)
    return ws, resolve_as_of(ws, as_of or None)


def priorities_board_tool(path: str, as_of: str = "") -> str:
    """Eisenhower-ranked goals/projects board from a workspace JSON file."""
    ws, when = _ws(path, as_of)
    return json.dumps(priorities_board(ws, when), default=str)


def followup_tracker_tool(path: str, as_of: str = "") -> str:
    """Decision log + follow-up tracker with overdue/owner/due flags."""
    ws, when = _ws(path, as_of)
    return json.dumps(decision_log(ws, when), default=str)


def delegation_tracker_tool(path: str, as_of: str = "") -> str:
    """Delegations by assignee with overdue, stale and workload counts."""
    ws, when = _ws(path, as_of)
    return json.dumps(delegation_tracker(ws, when), default=str)


def weekly_review_tool(path: str, as_of: str = "") -> str:
    """7-day weekly review: completed, decisions, overdue, next deadlines."""
    ws, when = _ws(path, as_of)
    return json.dumps(_weekly_review(ws, when), default=str)


def meeting_prep_tool(notes_path: str) -> str:
    """Extractive meeting prep brief from a supplied notes file."""
    return json.dumps(_meeting_prep(notes_path), default=str)


def briefing_pack_tool(path: str, reports_dir: str = "",
                       as_of: str = "") -> str:
    """Briefing pack: top priorities, follow-ups, recent decisions, and
    extractive summaries of agent report files in reports_dir if present."""
    ws, when = _ws(path, as_of)
    return json.dumps(_briefing(ws, when, reports_dir or None), default=str)


try:
    from langchain_core.tools import tool

    priorities_board_tool = tool(priorities_board_tool)
    followup_tracker_tool = tool(followup_tracker_tool)
    delegation_tracker_tool = tool(delegation_tracker_tool)
    weekly_review_tool = tool(weekly_review_tool)
    meeting_prep_tool = tool(meeting_prep_tool)
    briefing_pack_tool = tool(briefing_pack_tool)
except ImportError:
    pass

TOOLS = [priorities_board_tool, followup_tracker_tool,
         delegation_tracker_tool, weekly_review_tool, meeting_prep_tool,
         briefing_pack_tool]
