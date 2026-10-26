"""Knowledge agent: retrieval + gateway.

``extract``/``classify`` call the real gateway service. ``ask`` first
retrieves keyword-scored chunks from the persisted knowledge store,
then asks the gateway a grounded question with that context — the
gateway call is real; when no backend is configured it fails with
``adapter_not_configured`` instead of inventing an answer.
"""

from __future__ import annotations

from agents._common import make_request
from knowledge.retrieval.retrieve import Retriever


class KnowledgeAgent:
    agent_id = "knowledge_agent"

    def __init__(self, gateway, data_dir: str | None = None) -> None:
        self.gateway = gateway
        self.data_dir = data_dir

    def extract(self, text: str, response_schema: dict | None = None):
        request = make_request(
            self.agent_id,
            "generate",
            "extract",
            text,
            output_mode="json_schema" if response_schema else "text",
            capabilities=["structured_output"] if response_schema else [],
            response_schema=response_schema,
            preferred_group="structured_extraction",
        )
        return self.gateway.infer(request)["output"]

    def classify(self, text: str):
        request = make_request(
            self.agent_id, "generate", "classify", text, preferred_group="fast_general"
        )
        return self.gateway.infer(request)["output"]

    def ask(self, question: str, top_k: int = 3):
        """Retrieve stored chunks, then ask the gateway with that context."""
        chunks = []
        if self.data_dir is not None:
            chunks = Retriever.from_store(self.data_dir).search(question, top_k=top_k)
        context = "\n".join(chunk["chunk"] for chunk in chunks)
        prompt = f"Context:\n{context}\n\nQuestion: {question}" if context else question
        request = make_request(
            self.agent_id,
            "generate",
            "answer_grounded",
            prompt,
            preferred_group="deep_reasoning",
        )
        return {
            "answer": self.gateway.infer(request)["output"],
            "sources": [{"doc_id": c["doc_id"], "source": c["source"]} for c in chunks],
        }
