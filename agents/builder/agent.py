"""Builder agent: gateway + patch proposer.

``propose_patch``/``plan_tools`` call the real gateway service.
``propose_patch_for_file`` reads a file through the root-confined
workspace reader, takes replacement text (from a gateway call or a
reviewer), and returns a real unified-diff proposal — it never writes.
Applying a proposal to disk is a separate, human-approved step.
"""

from __future__ import annotations

from agents._common import make_request
from tools.patch_proposer.proposer import PatchProposal, propose_patch


class BuilderAgent:
    agent_id = "builder_agent"

    def __init__(self, gateway) -> None:
        self.gateway = gateway

    def propose_patch(self, description: str):
        request = make_request(
            self.agent_id,
            "generate",
            "code_patch",
            description,
            capabilities=["tool_calls"],
            preferred_group="code_specialist",
        )
        return self.gateway.infer(request)["output"]

    def plan_tools(self, goal: str):
        request = make_request(
            self.agent_id,
            "generate",
            "plan_tools",
            goal,
            capabilities=["tool_calls"],
            preferred_group="tool_planner",
        )
        return self.gateway.infer(request)["output"]

    def propose_patch_for_file(
        self, reader, rel_path: str, replacement: str
    ) -> PatchProposal:
        """Build a unified-diff proposal for a workspace file. Read-only."""
        original = reader.read_text(rel_path)
        return propose_patch(rel_path, original, replacement)
