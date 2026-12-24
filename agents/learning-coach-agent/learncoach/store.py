"""JSON store: {"plans":[],"cards":[],"log":[]}. Missing file = empty store."""
from __future__ import annotations
import json
from pathlib import Path
class LearnError(ValueError): pass
def load_store(path):
    p=Path(path)
    if not p.exists(): return {"plans":[],"cards":[],"log":[]}
    try: data=json.loads(p.read_text(encoding="utf-8"))
    except Exception as e: raise LearnError(f"invalid JSON in {path}: {e}")
    if not isinstance(data,dict): raise LearnError("store must be a JSON object")
    for k in ("plans","cards","log"): data.setdefault(k,[])
    return data
def save_store(path,data): Path(path).write_text(json.dumps(data,indent=2),encoding="utf-8")
def load_json(path):
    p=Path(path)
    if not p.exists(): raise LearnError(f"file not found: {path}")
    try: return json.loads(p.read_text(encoding="utf-8"))
    except Exception as e: raise LearnError(f"invalid JSON in {path}: {e}")
