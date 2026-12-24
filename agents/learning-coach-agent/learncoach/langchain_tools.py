"""LangChain tools (plain functions returning JSON strings if langchain_core absent)."""
from __future__ import annotations
import json
from pathlib import Path
from .progress import progress_report, skill_gaps
from .quiz import generate_quiz
from .srs import due_cards
from .store import load_json, load_store
SYSTEM_PROMPT = "You are the learning coach agent. Generic study tooling over material the user supplies; you invent no curriculum.\n- Topics, cards, notes, levels and log entries come from the user. Missing ones are unavailable - ask or say so, never fabricate a syllabus, definition or score.\n- Quiz questions are heuristic extractions from supplied notes ('Term: definition' lines, cloze blanks); label them as such and never add facts not in the notes.\n- SM-2 scheduling: state grade, ease factor, interval and due date from the tool. Retention/streaks come only from the supplied log.\n- Skill levels are self-assessed unless the user supplied test results; say which.\n- Synthetic/example data must be called synthetic every time its numbers are quoted."
def due_today(path: str, as_of: str = "") -> str:
    """SM-2 cards due on/before as_of (ISO date; empty = today) from a store JSON."""
    return json.dumps(due_cards(load_store(path)["cards"], as_of or None))
def quiz_from_notes(path: str, max_questions: int = 20) -> str:
    """Heuristic definition/cloze quiz extracted from a supplied notes text file."""
    return json.dumps(generate_quiz(Path(path).read_text(encoding="utf-8"), max_questions))
def progress_from_log(path: str) -> str:
    """Retention % and streak from a log JSON file (list, or store with 'log')."""
    data = load_json(path); log = data.get("log", []) if isinstance(data, dict) else data
    return json.dumps(progress_report(log))
def skill_gap_map(path: str) -> str:
    """Current-vs-target skill gaps from a JSON file (list, or {'skills': [...]})."""
    data = load_json(path); skills = data.get("skills", []) if isinstance(data, dict) else data
    return json.dumps(skill_gaps(skills))
try:
    from langchain_core.tools import tool
    due_today = tool(due_today); quiz_from_notes = tool(quiz_from_notes)
    progress_from_log = tool(progress_from_log); skill_gap_map = tool(skill_gap_map)
except ImportError:
    pass
TOOLS = [due_today, quiz_from_notes, progress_from_log, skill_gap_map]
