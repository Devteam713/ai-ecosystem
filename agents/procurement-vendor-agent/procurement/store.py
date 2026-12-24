"""JSON store: {"vendors":[],"contracts":[],"requests":[]}. Missing file = empty store."""
from __future__ import annotations
import json
from pathlib import Path
class ProcurementError(ValueError): pass
def load_store(path):
    p=Path(path)
    if not p.exists(): return {"vendors":[],"contracts":[],"requests":[]}
    try: data=json.loads(p.read_text(encoding="utf-8"))
    except Exception as e: raise ProcurementError(f"invalid JSON in {path}: {e}")
    if not isinstance(data,dict): raise ProcurementError("store must be a JSON object")
    for k in ("vendors","contracts","requests"): data.setdefault(k,[])
    return data
def save_store(path,data): Path(path).write_text(json.dumps(data,indent=2),encoding="utf-8")
def load_json(path):
    p=Path(path)
    if not p.exists(): raise ProcurementError(f"file not found: {path}")
    try: return json.loads(p.read_text(encoding="utf-8"))
    except Exception as e: raise ProcurementError(f"invalid JSON in {path}: {e}")
