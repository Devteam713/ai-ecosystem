"""Shared request builder for thin agents.

Agents do not contain model logic; they build a well-formed gateway
request and hand it to the injected gateway service. Authorization is
decided by gateway policy, never by these builders.
"""

from __future__ import annotations

import uuid


def make_request(
    agent_id: str,
    operation: str,
    task_type: str | None,
    message: str,
    task_id: str | None = None,
    preferred_group: str | None = None,
    output_mode: str = "text",
    capabilities: list | None = None,
    response_schema: dict | None = None,
    timeout_ms: int = 30000,
    max_output_tokens: int = 256,
    max_inference_attempts: int = 2,
    local_only: bool = True,
) -> dict:
    headers: dict = {
        "schema_version": "1.0",
        "request_id": f"req-{uuid.uuid4().hex[:16]}",
        "task_id": task_id or f"task-{uuid.uuid4().hex[:12]}",
        "agent_id": agent_id,
        "operation": operation,
        "routing": {"strategy": "policy_default"},
        "limits": {"timeout_ms": timeout_ms},
        "privacy": {"local_only": local_only, "persist_content": False},
    }
    if operation == "generate":
        headers["task_type"] = task_type
        headers["requirements"] = {
            "output_mode": output_mode,
            "capabilities": list(capabilities or []),
        }
        headers["limits"]["max_output_tokens"] = max_output_tokens
        headers["limits"]["max_inference_attempts"] = max_inference_attempts
    if preferred_group is not None:
        headers["routing"]["preferred_group"] = preferred_group
    payload: dict = {"messages": [{"role": "user", "content": message}]}
    if response_schema is not None:
        payload["response_schema"] = response_schema
    return {"headers": headers, "payload": payload}
