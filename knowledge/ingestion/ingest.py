"""Knowledge ingestion: split text into chunks with a stable document id.

When a store directory is given, ingested documents persist as JSON
(one file per document) under ``knowledge/`` inside the shared data
directory, so retrieval in another process sees the same documents.
"""

from __future__ import annotations

import hashlib
import json
import os
from dataclasses import dataclass, field

from core.store.store import atomic_write_json, resolve_data_dir


@dataclass
class Document:
    doc_id: str
    text: str
    source: str
    chunks: list[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {
            "doc_id": self.doc_id,
            "text": self.text,
            "source": self.source,
            "chunks": list(self.chunks),
        }

    @classmethod
    def from_dict(cls, data: dict) -> "Document":
        return cls(
            doc_id=data["doc_id"],
            text=data["text"],
            source=data["source"],
            chunks=list(data.get("chunks", [])),
        )


class Ingestor:
    def __init__(self, data_dir: str | None = None) -> None:
        self.data_dir = resolve_data_dir(data_dir) if data_dir else None
        self.knowledge_dir = (
            os.path.join(self.data_dir, "knowledge") if self.data_dir else None
        )

    def ingest(self, text: str, source: str) -> Document:
        chunks = [part.strip() for part in text.split("\n\n") if part.strip()]
        doc_id = hashlib.sha256(f"{source}|{text}".encode("utf-8")).hexdigest()[:16]
        document = Document(doc_id=doc_id, text=text, source=source, chunks=chunks or [text])
        if self.knowledge_dir is not None:
            atomic_write_json(
                os.path.join(self.knowledge_dir, f"{doc_id}.json"), document.to_dict()
            )
        return document

    def load_all(self) -> list[Document]:
        if self.knowledge_dir is None or not os.path.isdir(self.knowledge_dir):
            return []
        documents = []
        for name in sorted(os.listdir(self.knowledge_dir)):
            if not name.endswith(".json"):
                continue
            with open(os.path.join(self.knowledge_dir, name), encoding="utf-8") as handle:
                documents.append(Document.from_dict(json.load(handle)))
        return documents
