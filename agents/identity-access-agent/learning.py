"""Feedback hook: record task outcomes for continuous learning.
Uses Agent Learning Core (learncore) if importable; otherwise appends to
.learning/experiences.jsonl locally for later ingestion. Feedback-driven
adaptation only -- not ML training. See LEARNING.md.
Secret-shaped text in task/notes is refused, never recorded or echoed."""
import json, datetime, re
from pathlib import Path
AGENT = "identity-access-agent"
_SECRET = re.compile(
    r"-----BEGIN [A-Z ]*PRIVATE KEY-----|\b(?:AKIA|ASIA)[0-9A-Z]{16}\b"
    r"|\b(?:ghp|gho|ghu|ghs|ghr)_[A-Za-z0-9]{20,}\b"
    r"|\bsk-(?:proj-)?[A-Za-z0-9_-]{20,}\b|\bxox[baprs]-[A-Za-z0-9-]{10,}\b"
    r"|\beyJ[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}\b"
    r"|(?i)\b(?:password|secret|api[_-]?key|token)\s*[:=]\s*\S+")
def record_feedback(task, outcome, feedback=None, notes=""):
    if _SECRET.search(f"{task} {notes}"):
        raise ValueError("refused: secret-shaped text in feedback; "
                         "not recorded (value not shown)")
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
