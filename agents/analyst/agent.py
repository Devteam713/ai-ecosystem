"""Analyst agent: thin gateway wrapper for summarization and QA."""

from __future__ import annotations

from agents._common import make_request


class AnalystAgent:
    agent_id = "analyst_agent"

    def __init__(self, gateway) -> None:
        self.gateway = gateway

    def summarize(self, text: str):
        request = make_request(
            self.agent_id,
            "generate",
            "summarize",
            text,
            preferred_group="fast_general",
        )
        return self.gateway.infer(request)["output"]

    def answer_grounded(self, text: str):
        request = make_request(
            self.agent_id,
            "generate",
            "answer_grounded",
            text,
            preferred_group="deep_reasoning",
        )
        return self.gateway.infer(request)["output"]
