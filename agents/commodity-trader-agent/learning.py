"""Feedback hook (fleet convention): Agent Learning Core if importable,
else local .learning/experiences.jsonl. Feedback-driven, not ML."""
import json, datetime
from pathlib import Path
AGENT="commodity-trader-agent"
def record_feedback(task,outcome,feedback=None,notes=""):
    rec={"agent":AGENT,"task":task,"outcome":outcome,"feedback":feedback,"notes":notes,
          "timestamp":datetime.datetime.now(datetime.timezone.utc).isoformat()}
    try:
        from learncore.experience import log_experience
        return log_experience(AGENT,task,outcome,feedback=feedback,notes=notes)
    except Exception:
        p=Path(__file__).resolve().parent/".learning"; p.mkdir(exist_ok=True)
        with open(p/"experiences.jsonl","a") as f: f.write(json.dumps(rec)+"\\n")
        return rec
if __name__=="__main__":
    import sys; print(json.dumps(record_feedback(sys.argv[1],sys.argv[2],float(sys.argv[3]) if len(sys.argv)>3 else None)))
