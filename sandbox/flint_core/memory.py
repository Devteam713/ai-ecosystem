"""Append-only agent memory (JSONL) with search. Secrets refused on write."""
import json, time, pathlib
from .safety import refuse_secret_shaped
class Memory:
    def __init__(self, path):
        self.path=pathlib.Path(path); self.path.parent.mkdir(parents=True, exist_ok=True)
    def remember(self, kind, text, evidence=""):
        if refuse_secret_shaped(text) or refuse_secret_shaped(evidence):
            return {"stored": False, "reason": "secret-shaped, refused"}
        rec={"ts": time.time(), "kind": kind, "text": str(text)[:2000], "evidence": str(evidence)[:500]}
        with self.path.open("a") as f: f.write(json.dumps(rec)+"\n")
        return {"stored": True, "record": rec}
    def recall(self, query="", limit=20):
        if not self.path.exists(): return []
        out=[]
        for line in self.path.read_text().splitlines():
            try: rec=json.loads(line)
            except ValueError: continue
            if not query or query.lower() in (rec.get("text","")+rec.get("kind","")).lower():
                out.append(rec)
        return out[-limit:]
