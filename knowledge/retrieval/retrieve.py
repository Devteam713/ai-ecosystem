"""Keyword retrieval over ingested documents.

Scores a chunk by token overlap with the query. This is a transparent
baseline over stored items — never canned results — not a semantic
search model. ``from_store`` loads documents persisted by the ingestor.
"""

from __future__ import annotations

import re

from knowledge.ingestion.ingest import Ingestor


def _tokens(text: str) -> set[str]:
    return set(re.findall(r"[a-z0-9]+", text.lower()))


class Retriever:
    def __init__(self, documents) -> None:
        self.documents = list(documents)

    @classmethod
    def from_store(cls, data_dir: str) -> "Retriever":
        return cls(Ingestor(data_dir).load_all())

    def search(self, query: str, top_k: int = 5) -> list[dict]:
        query_tokens = _tokens(query)
        if not query_tokens:
            return []
        scored = []
        for doc in self.documents:
            for chunk in doc.chunks:
                overlap = len(query_tokens & _tokens(chunk))
                if overlap:
                    scored.append(
                        {
                            "doc_id": doc.doc_id,
                            "source": doc.source,
                            "chunk": chunk,
                            "score": overlap / len(query_tokens),
                        }
                    )
        scored.sort(key=lambda item: item["score"], reverse=True)
        return scored[:top_k]
