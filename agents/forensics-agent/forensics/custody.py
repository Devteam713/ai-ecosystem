"""Chain-of-custody / analysis log: append-only, hash-chained entries
for transfers and analysis actions on registered artifacts (the same
tamper-evident pattern as the IR agent's evidence register, but
analysis-focused: who held the artifact, who analyzed it, what was done).

    entry_hash = sha256(canonical_json({seq, artifact_id, action, actor,
        from_holder, to_holder, at, note, prev_hash}))

`verify_chain` recomputes every link. Editing, deleting, or reordering
an entry breaks the chain. Honest limit: tamper-evident, not
tamper-proof -- anyone with write access to the state file could
recompute a self-consistent chain. Anchor the head hash somewhere the
file's writers cannot reach for real assurance. This log records custody
of supplied artifacts; it is not forensic imaging or legal certification.
"""
from __future__ import annotations
import hashlib
import json
from datetime import datetime, timezone
from .safety import refuse_secret, sanitize_obj

GENESIS = "0" * 64
ACTIONS = ("received", "transfer", "analysis", "stored", "released")
_FIELDS = ("seq", "artifact_id", "action", "actor", "from_holder",
           "to_holder", "at", "note", "prev_hash")


def _entry_hash(entry: dict) -> str:
    canonical = json.dumps({k: entry.get(k) for k in _FIELDS},
                           sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


class CustodyLog:
    def __init__(self, entries=None):
        self.entries = list(entries or [])

    def add(self, artifact_id, action, actor, from_holder=None,
            to_holder=None, at=None, note=None):
        if not str(artifact_id or "").strip():
            raise ValueError("artifact_id is required")
        if action not in ACTIONS:
            raise ValueError(f"action must be one of {ACTIONS}, "
                             f"got {action!r}")
        if not str(actor or "").strip():
            raise ValueError("actor is required (who performed the action)")
        if action == "transfer" and not (from_holder and to_holder):
            raise ValueError("transfer requires --from and --to holders")
        refuse_secret(note, "custody note")
        entry = {
            "seq": len(self.entries) + 1,
            "artifact_id": str(artifact_id).strip(),
            "action": action,
            "actor": str(actor).strip(),
            "from_holder": from_holder,
            "to_holder": to_holder,
            "at": at or datetime.now(timezone.utc).isoformat(),
            "note": (str(note).strip() if note else None),
            "prev_hash": (self.entries[-1]["entry_hash"]
                          if self.entries else GENESIS),
        }
        entry["entry_hash"] = _entry_hash(entry)
        self.entries.append(entry)
        return sanitize_obj(entry)

    def list(self, artifact_id=None):
        items = [e for e in self.entries
                 if artifact_id is None
                 or e.get("artifact_id") == artifact_id]
        return sanitize_obj(items)

    def verify(self) -> dict:
        prev = GENESIS
        for i, entry in enumerate(self.entries, 1):
            if entry.get("seq") != i:
                return {"valid": False, "entries": len(self.entries),
                        "first_break": {"seq": i,
                                        "problem": "sequence mismatch "
                                                   "(entry deleted or "
                                                   "reordered)"}}
            if entry.get("prev_hash") != prev:
                return {"valid": False, "entries": len(self.entries),
                        "first_break": {"seq": i,
                                        "problem": "prev_hash does not "
                                                   "match previous "
                                                   "entry_hash (chain "
                                                   "broken)"}}
            if entry.get("entry_hash") != _entry_hash(entry):
                return {"valid": False, "entries": len(self.entries),
                        "first_break": {"seq": i,
                                        "problem": "entry_hash mismatch "
                                                   "(entry content was "
                                                   "modified)"}}
            prev = entry["entry_hash"]
        return {"valid": True, "entries": len(self.entries),
                "head_hash": (self.entries[-1]["entry_hash"]
                              if self.entries else None),
                "note": "tamper-evident, not tamper-proof; anchor "
                        "head_hash outside this file for assurance"}
