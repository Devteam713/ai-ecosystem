"""Feedback hook: record task outcomes for continuous learning.
Uses Agent Learning Core (learncore) if importable; otherwise appends to
.learning/experiences.jsonl locally. Feedback-driven adaptation only --
not ML training. See LEARNING.md. Secret-shaped text refused un-echoed."""
import json, datetime, re
from pathlib import Path
AGENT = "release-engineering-agent"
_SECRET=re.compile(r"(?i)-----BEGIN [A-Z ]*PRIVATE KEY-----|\bAKIA[0-9A-Z]{16}\b|\b(?:password|secret|api[_-]?key|token)\s*[:=]\s*\S+")
def record_feedback(task, outcome, feedback=None, notes=""):
    if _SECRET.search(f"{task} {notes}"):
        raise ValueError("refused: secret-shaped text in feedback; not recorded or echoed")
    rec={"agent":AGENT,"task":task,"outcome":outcome,"feedback":feedback,"notes":notes,
          "timestamp":datetime.datetime.now(datetime.timezone.utc).isoformat()}
    try:
        from learncore.experience import log_experience
        return log_experience(AGENT, task, outcome, feedback=feedback, notes=notes)
    except Exception:
        p=Path(__file__).resolve().parent/".learning"; p.mkdir(exist_ok=True)
        with open(p/"experiences.jsonl","a") as f: f.write(json.dumps(rec)+"\n")
        return rec
if __name__=="__main__":
    import sys; print(json.dumps(record_feedback(sys.argv[1],sys.argv[2],float(sys.argv[3]) if len(sys.argv)>3 else None)))
