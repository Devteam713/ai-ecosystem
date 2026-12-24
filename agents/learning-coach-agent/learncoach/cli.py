"""CLI: python3 -m learncoach <command>. JSON stdout. Exit 0 ok, 2 usage/input error."""
from __future__ import annotations
import argparse, json, sys
from pathlib import Path
from .plans import add_plan, add_session, plan_summary
from .progress import progress_report, skill_gaps
from .quiz import generate_quiz
from .srs import add_card, due_cards, new_card, review_in_store
from .store import LearnError, load_json, load_store, save_store
EXAMPLES = Path(__file__).resolve().parent.parent / "examples"
def _demo():
    store = load_store(EXAMPLES / "synthetic_learn_store.json")
    notes = (EXAMPLES / "synthetic_notes.txt").read_text(encoding="utf-8")
    skills = load_json(EXAMPLES / "synthetic_skills.json")
    # Show SM-2 in action on a copy of the first card, graded 5 on 2026-12-24.
    from .srs import review_card
    sample = review_card(dict(store["cards"][0]), 5, "2026-12-24")
    return {"demo": True, "data_label": "SYNTHETIC SAMPLE DATA - generated example, not Erik's real study record",
      "plans": [plan_summary(p, "2026-12-24") for p in store["plans"]],
      "due_as_of_2026-12-24": due_cards(store["cards"], "2026-12-24"),
      "sm2_sample_review_grade5": sample,
      "quiz_from_synthetic_notes": generate_quiz(notes),
      "progress": progress_report(store["log"]),
      "skill_gaps": skill_gaps(skills["skills"])}
def main(argv=None):
    p = argparse.ArgumentParser(prog="learncoach", description="Study plans, SM-2 repetition, quiz-from-notes, progress, skill gaps. No invented curriculum.")
    sub = p.add_subparsers(dest="cmd", required=True)
    sp = sub.add_parser("add-plan"); sp.add_argument("--store", required=True); sp.add_argument("--name", required=True)
    sp.add_argument("--topics", default="", help="comma-separated topics you supply"); sp.add_argument("--target-date", default=None)
    sp = sub.add_parser("list-plans"); sp.add_argument("--store", required=True); sp.add_argument("--as-of", default=None)
    sp = sub.add_parser("add-session"); sp.add_argument("--store", required=True); sp.add_argument("--plan", required=True)
    sp.add_argument("--date", default=None); sp.add_argument("--topic", default="unavailable")
    sp.add_argument("--minutes", type=int, default=None); sp.add_argument("--done", action="store_true")
    sp = sub.add_parser("add-card"); sp.add_argument("--store", required=True); sp.add_argument("--id", required=True)
    sp.add_argument("--front", required=True); sp.add_argument("--back", default="unavailable"); sp.add_argument("--today", default=None)
    sp = sub.add_parser("due"); sp.add_argument("--store", required=True); sp.add_argument("--as-of", default=None)
    sp = sub.add_parser("review"); sp.add_argument("--store", required=True); sp.add_argument("--id", required=True)
    sp.add_argument("--grade", type=int, required=True, help="SM-2 grade 0..5"); sp.add_argument("--today", default=None)
    sp = sub.add_parser("quiz"); sp.add_argument("notes_file"); sp.add_argument("--max-questions", type=int, default=20)
    sp = sub.add_parser("progress"); sp.add_argument("file", help="log JSON or store JSON")
    sp = sub.add_parser("gaps"); sp.add_argument("file", help="skills JSON")
    sub.add_parser("demo", help="run on labeled synthetic example data")
    args = p.parse_args(argv)
    try:
        if args.cmd == "demo": out = _demo()
        elif args.cmd == "quiz":
            path = Path(args.notes_file)
            if not path.exists(): raise LearnError(f"file not found: {args.notes_file}")
            out = generate_quiz(path.read_text(encoding="utf-8"), args.max_questions)
        elif args.cmd == "progress":
            data = load_json(args.file); out = progress_report(data.get("log", []) if isinstance(data, dict) else data)
        elif args.cmd == "gaps":
            data = load_json(args.file); out = skill_gaps(data.get("skills", []) if isinstance(data, dict) else data)
        else:
            store = load_store(args.store)
            if args.cmd == "add-plan":
                out = add_plan(store, {"name": args.name, "topics": [t.strip() for t in args.topics.split(",") if t.strip()], "target_date": args.target_date}); save_store(args.store, store)
            elif args.cmd == "list-plans": out = {"plans": [plan_summary(pl, args.as_of) for pl in store["plans"]]}
            elif args.cmd == "add-session":
                out = add_session(store, args.plan, {"date": args.date, "topic": args.topic, "minutes": args.minutes, "done": args.done}); save_store(args.store, store)
            elif args.cmd == "add-card":
                out = add_card(store, new_card(args.id, args.front, args.back, args.today)); save_store(args.store, store)
            elif args.cmd == "due": out = due_cards(store["cards"], args.as_of)
            elif args.cmd == "review":
                out = review_in_store(store, args.id, args.grade, args.today); save_store(args.store, store)
        print(json.dumps(out, indent=2, default=str)); return 0
    except (LearnError, ValueError) as e:
        print(f"error: {e}", file=sys.stderr); return 2
