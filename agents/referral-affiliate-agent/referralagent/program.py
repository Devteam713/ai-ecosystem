
"""Program tracker: summarize a supplied program config JSON.
Missing fields are unavailable, never defaulted silently."""
from __future__ import annotations
import json
from pathlib import Path
from .ingest import IngestError

KNOWN = ("name", "status", "commission_rate", "flat_commission",
         "cookie_days", "min_payout", "start_date", "currency",
         "terms_url", "notes")

def program_summary(path):
    p = Path(path)
    if not p.is_file():
        raise IngestError(f"file not found: {path}")
    try:
        cfg = json.loads(p.read_text(encoding="utf-8-sig"))
    except json.JSONDecodeError as e:
        raise IngestError(f"invalid JSON: {e}") from e
    if not isinstance(cfg, dict):
        raise IngestError("program config must be a JSON object")
    programs = cfg.get("programs") if isinstance(cfg.get("programs"), list) else [cfg]
    out = []
    for prog in programs:
        if not isinstance(prog, dict):
            raise IngestError("each program must be a JSON object")
        out.append({
            "fields": {k: prog.get(k) for k in KNOWN},
            "missing_fields": [k for k in KNOWN if prog.get(k) in (None, "")],
            "extra_fields": sorted(set(prog) - set(KNOWN) - {"synthetic"}),
            "synthetic_sample": bool(prog.get("synthetic") or cfg.get("synthetic")),
        })
    return {"source": str(path), "programs": out,
            "note": "Tracker view of supplied config only; missing fields "
                    "are listed, not defaulted."}
