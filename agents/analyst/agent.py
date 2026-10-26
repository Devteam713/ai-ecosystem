
"""Analyst agent for the Sentenial-X AI ecosystem.

This agent delegates model execution to the shared model gateway.
It does not bypass gateway policy or execute tools directly.
"""

from __future__ import annotations

from typing import Any

from agents._common import GatewayAgent


class AnalystAgent(GatewayAgent):
    """Analyze supplied evidence and return a structured analysis result."""

    name = "analyst"

    def analyze(
        self,
        evidence: str,
        *,
        context: dict[str, Any] | None = None,
    ) -> Any:
        """Submit evidence for analysis through the configured gateway.

        Args:
            evidence: Text or evidence summary to analyze.
            context: Optional non-sensitive task context.

        Returns:
            The result returned by the shared gateway wrapper.

        Raises:
            ValueError: If evidence is empty or contains only whitespace.
            Exceptions from the gateway are propagated to the caller.
        """
        if not isinstance(evidence, str) or not evidence.strip():
            raise ValueError("evidence must be a non-empty string")

        payload = {
            "task": "analyze",
            "evidence": evidence.strip(),
            "context": context or {},
        }

        return self.run(payload)
        
