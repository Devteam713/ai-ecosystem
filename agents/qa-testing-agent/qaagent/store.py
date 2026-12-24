"""JSON store: {"cases":[],"bugs":[],"suites":[]}. Missing file = empty store (stated, not invented data)."""
from __future__ import annotations
import json
from pathlib import Path
class QAError(ValueError): pass
def load_store(path):
    p=Path(path)
    if not p.exists(): return {"cases":[],"bugs":[],"suites":[]}
    try: data=json.loads(p.read_text(encoding="utf-8"))
    except Exception as e: raise QAError(f"invalid JSON in {path}: {e}")
    if isinstance(data,list): data={"cases":data}
    if not isinstance(data,dict): raise QAError("store must be a JSON object")
    for k in ("cases","bugs","suites"): data.setdefault(k,[])
    return data
def save_store(path,data):
    Path(path).write_text(json.dumps(data,indent=2),encoding="utf-8")
def load_json(path):
    p=Path(path)
    if not p.exists(): raise QAError(f"file not found: {path}")
    try: return json.loads(p.read_text(encoding="utf-8"))
    except Exception as e: raise QAError(f"invalid JSON in {path}: {e}")
