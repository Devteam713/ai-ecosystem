"""Provenance: source + content hash for every ingested document.

When a store directory is given, records persist as JSON (one file per
document) under ``provenance/`` inside the shared data directory.
"""

from __future__ import annotations

import hashlib
import json
import os
import time
from dataclasses import dataclass, field

from core.store.store import atomic_write_json, resolve_data_dir


@dataclass
class ProvenanceRecord:
    doc_id: str
    source: str
    sha256: str
    ingested_at: float = field(default_factory=time.time)

    def to_dict(self) -> dict:
        return {
            "doc_id": self.doc_id,
            "source": self.source,
            "sha256": self.sha256,
            "ingested_at": self.ingested_at,
        }

    @classmethod
    def from_dict(cls, data: dict) -> "ProvenanceRecord":
        return cls(
            doc_id=data["doc_id"],
            source=data["source"],
            sha256=data["sha256"],
            ingested_at=data.get("ingested_at", 0.0),
        )


class ProvenanceStore:
    def __init__(self, data_dir: str | None = None) -> None:
        self._records: dict[str, ProvenanceRecord] = {}
        self.data_dir = resolve_data_dir(data_dir) if data_dir else None
        self.provenance_dir = (
            os.path.join(self.data_dir, "provenance") if self.data_dir else None
        )
        if self.provenance_dir is not None and os.path.isdir(self.provenance_dir):
            for name in sorted(os.listdir(self.provenance_dir)):
                if not name.endswith(".json"):
                    continue
                with open(os.path.join(self.provenance_dir, name), encoding="utf-8") as handle:
                    record = ProvenanceRecord.from_dict(json.load(handle))
                self._records[record.doc_id] = record

    def record(self, document) -> ProvenanceRecord:
        entry = ProvenanceRecord(
            doc_id=document.doc_id,
            source=document.source,
            sha256=hashlib.sha256(document.text.encode("utf-8")).hexdigest(),
        )
        self._records[document.doc_id] = entry
        if self.provenance_dir is not None:
            atomic_write_json(
                os.path.join(self.provenance_dir, f"{document.doc_id}.json"),
                entry.to_dict(),
            )
        return entry

    def get(self, doc_id: str) -> ProvenanceRecord | None:
        return self._records.get(doc_id)
