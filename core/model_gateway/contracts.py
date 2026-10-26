"""Agent Request Headers validation (shape only — never authorization).

This module enforces the full header contract:

- ``schema_version`` must be ``"1.0"``.
- Required: ``request_id``, ``task_id``, ``agent_id``, ``operation``,
  ``limits`` (with ``timeout_ms``).
- ``operation`` in {generate, embed, rerank}.
- ``task_type`` in {classify, extract, transform, summarize,
  answer_grounded, code_explain, code_patch, plan_tools, synthesize}.
- ``routing.strategy`` in {policy_default, prefer_latency,
  prefer_efficiency, prefer_quality}.
- ``routing.preferred_group`` in {fast_general, structured_extraction,
  tool_planner, code_specialist, deep_reasoning, embedding, reranker}.
- ``requirements.output_mode`` in {text, json_schema, tool_calls}.
- ``requirements.capabilities`` is a subset of {structured_output,
  tool_calls, image_input, audio_input}, at most 4, unique.
- ``limits.timeout_ms`` required, integer >= 1 (total budget including
  queueing and retries). ``limits.max_output_tokens`` integer >= 1.
  ``limits.max_inference_attempts`` integer >= 1 (initial + retries +
  escalation).
- ``privacy.local_only`` / ``privacy.persist_content`` booleans.
- Identifiers (request_id, task_id, agent_id, parent_request_id,
  workflow_id, workflow_step_id) match
  ``^[A-Za-z0-9][A-Za-z0-9._:-]*$`` and are 1-128 chars.
- Unknown fields are REJECTED at every level (additionalProperties false).

Conditional rules:
- generate: ``task_type`` AND ``max_output_tokens`` required;
  ``preferred_group`` (if present) must be a generate group
  (fast_general, structured_extraction, tool_planner, code_specialist,
  deep_reasoning).
- embed / rerank: ``task_type``, ``requirements``, and
  ``max_output_tokens`` are FORBIDDEN; ``preferred_group`` is required and
  must be ``"embedding"`` (embed) or ``"reranker"`` (rerank).

CRITICAL SEMANTIC: these headers DO NOT grant authorization. Validation
only checks shape. Authorization lives in ``policy.py``.
``local_only=true`` ADDS a local-only restriction; ``local_only=false``
does NOT authorize remote execution. ``persist_content=false`` PROHIBITS
gateway persistence of prompt/response content; ``persist_content=true``
is still subject to policy.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

SCHEMA_VERSION = "1.0"

OPERATIONS = ("generate", "embed", "rerank")
TASK_TYPES = (
    "classify",
    "extract",
    "transform",
    "summarize",
    "answer_grounded",
    "code_explain",
    "code_patch",
    "plan_tools",
    "synthesize",
)
STRATEGIES = ("policy_default", "prefer_latency", "prefer_efficiency", "prefer_quality")
PREFERRED_GROUPS = (
    "fast_general",
    "structured_extraction",
    "tool_planner",
    "code_specialist",
    "deep_reasoning",
    "embedding",
    "reranker",
)
GENERATE_GROUPS = (
    "fast_general",
    "structured_extraction",
    "tool_planner",
    "code_specialist",
    "deep_reasoning",
)
OUTPUT_MODES = ("text", "json_schema", "tool_calls")
CAPABILITIES = ("structured_output", "tool_calls", "image_input", "audio_input")

_IDENTIFIER_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._:-]*$")
_IDENTIFIER_FIELDS = (
    "request_id",
    "task_id",
    "agent_id",
    "parent_request_id",
    "workflow_id",
    "workflow_step_id",
)
_HEADER_FIELDS = set(_IDENTIFIER_FIELDS) | {
    "schema_version",
    "operation",
    "task_type",
    "routing",
    "requirements",
    "limits",
    "privacy",
}
_ROUTING_FIELDS = {"strategy", "preferred_group"}
_REQUIREMENTS_FIELDS = {"output_mode", "capabilities"}
_LIMITS_FIELDS = {"timeout_ms", "max_output_tokens", "max_inference_attempts"}
_PRIVACY_FIELDS = {"local_only", "persist_content"}
_PAYLOAD_FIELDS = {"messages", "response_schema", "input", "texts", "query", "documents"}
_MESSAGE_FIELDS = {"role", "content"}


class GatewayError(Exception):
    """Typed gateway failure. Carries a machine-readable code only.

    Never includes tracebacks, request content, or secrets in its message.
    """

    def __init__(self, code: str, message: str, retryable: bool = False) -> None:
        super().__init__(f"{code}: {message}")
        self.code = code
        self.message = message
        self.retryable = retryable


def _invalid(message: str) -> GatewayError:
    return GatewayError("invalid_request", message)


def _require_dict(value, field: str) -> dict:
    if not isinstance(value, dict):
        raise _invalid(f"{field} must be an object")
    return value


def _reject_unknown(mapping: dict, allowed: set, field: str) -> None:
    for key in mapping:
        if key not in allowed:
            raise _invalid(f"unknown field {key!r} in {field}")


def _is_int(value) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def _check_identifier(value, field: str) -> None:
    if not isinstance(value, str):
        raise _invalid(f"{field} must be a string")
    if not 1 <= len(value) <= 128:
        raise _invalid(f"{field} must be 1-128 characters")
    if not _IDENTIFIER_RE.match(value):
        raise _invalid(f"{field} has an invalid format")


def _check_int_at_least(value, field: str, minimum: int) -> None:
    if not _is_int(value) or value < minimum:
        raise _invalid(f"{field} must be an integer >= {minimum}")


@dataclass
class ValidatedRequest:
    schema_version: str
    request_id: str
    task_id: str
    agent_id: str
    operation: str
    task_type: str | None
    routing_strategy: str
    preferred_group: str | None
    output_mode: str
    capabilities: list
    timeout_ms: int
    max_output_tokens: int | None
    max_inference_attempts: int
    local_only: bool
    persist_content: bool
    parent_request_id: str | None = None
    workflow_id: str | None = None
    workflow_step_id: str | None = None
    messages: list = field(default_factory=list)
    response_schema: dict | None = None
    payload: dict = field(default_factory=dict)

    def input_chars(self) -> int:
        """Total input characters across messages and payload text fields."""
        total = 0
        for message in self.messages:
            total += len(message.get("content", ""))
        payload = self.payload
        if isinstance(payload.get("input"), str):
            total += len(payload["input"])
        if isinstance(payload.get("texts"), list):
            total += sum(len(t) for t in payload["texts"] if isinstance(t, str))
        if isinstance(payload.get("query"), str):
            total += len(payload["query"])
        if isinstance(payload.get("documents"), list):
            for doc in payload["documents"]:
                if isinstance(doc, str):
                    total += len(doc)
                elif isinstance(doc, dict) and isinstance(doc.get("text"), str):
                    total += len(doc["text"])
        return total


def _validate_headers(headers: dict) -> dict:
    headers = _require_dict(headers, "headers")
    _reject_unknown(headers, _HEADER_FIELDS, "headers")

    if headers.get("schema_version") != SCHEMA_VERSION:
        raise _invalid('schema_version must be "1.0"')
    for field in ("request_id", "task_id", "agent_id", "operation"):
        if field not in headers:
            raise _invalid(f"missing required field {field!r}")
    for field in _IDENTIFIER_FIELDS:
        if field in headers and headers[field] is not None:
            _check_identifier(headers[field], field)

    operation = headers["operation"]
    if operation not in OPERATIONS:
        raise _invalid(f"unsupported operation {operation!r}")

    task_type = headers.get("task_type")
    if task_type is not None and task_type not in TASK_TYPES:
        raise _invalid(f"unsupported task_type {task_type!r}")

    routing = headers.get("routing", {})
    routing = _require_dict(routing, "routing")
    _reject_unknown(routing, _ROUTING_FIELDS, "routing")
    strategy = routing.get("strategy", "policy_default")
    if strategy not in STRATEGIES:
        raise _invalid(f"unsupported routing strategy {strategy!r}")
    preferred_group = routing.get("preferred_group")
    if preferred_group is not None and preferred_group not in PREFERRED_GROUPS:
        raise _invalid(f"unsupported preferred_group {preferred_group!r}")

    requirements_present = "requirements" in headers
    requirements = headers.get("requirements", {})
    requirements = _require_dict(requirements, "requirements")
    _reject_unknown(requirements, _REQUIREMENTS_FIELDS, "requirements")
    output_mode = requirements.get("output_mode", "text")
    if output_mode not in OUTPUT_MODES:
        raise _invalid(f"unsupported output_mode {output_mode!r}")
    capabilities = requirements.get("capabilities", [])
    if not isinstance(capabilities, list):
        raise _invalid("capabilities must be a list")
    if len(capabilities) > 4:
        raise _invalid("capabilities must contain at most 4 entries")
    if len(set(capabilities)) != len(capabilities):
        raise _invalid("capabilities must be unique")
    for capability in capabilities:
        if capability not in CAPABILITIES:
            raise _invalid(f"unsupported capability {capability!r}")

    if "limits" not in headers:
        raise _invalid("missing required field 'limits'")
    limits = _require_dict(headers["limits"], "limits")
    _reject_unknown(limits, _LIMITS_FIELDS, "limits")
    if "timeout_ms" not in limits:
        raise _invalid("missing required field 'timeout_ms'")
    _check_int_at_least(limits["timeout_ms"], "timeout_ms", 1)
    max_output_tokens = limits.get("max_output_tokens")
    if max_output_tokens is not None:
        _check_int_at_least(max_output_tokens, "max_output_tokens", 1)
    max_inference_attempts = limits.get("max_inference_attempts", 1)
    _check_int_at_least(max_inference_attempts, "max_inference_attempts", 1)

    privacy = headers.get("privacy", {})
    privacy = _require_dict(privacy, "privacy")
    _reject_unknown(privacy, _PRIVACY_FIELDS, "privacy")
    local_only = privacy.get("local_only", False)
    persist_content = privacy.get("persist_content", False)
    if not isinstance(local_only, bool):
        raise _invalid("privacy.local_only must be a boolean")
    if not isinstance(persist_content, bool):
        raise _invalid("privacy.persist_content must be a boolean")

    # Conditional rules.
    if operation == "generate":
        if task_type is None:
            raise _invalid("operation 'generate' requires task_type")
        if max_output_tokens is None:
            raise _invalid("operation 'generate' requires limits.max_output_tokens")
        if preferred_group is not None and preferred_group not in GENERATE_GROUPS:
            raise _invalid(
                "operation 'generate' preferred_group must be a generate group"
            )
    elif operation == "embed":
        if task_type is not None:
            raise _invalid("operation 'embed' forbids task_type")
        if requirements_present:
            raise _invalid("operation 'embed' forbids requirements")
        if "max_output_tokens" in limits:
            raise _invalid("operation 'embed' forbids limits.max_output_tokens")
        if preferred_group != "embedding":
            raise _invalid("operation 'embed' requires preferred_group 'embedding'")
    elif operation == "rerank":
        if task_type is not None:
            raise _invalid("operation 'rerank' forbids task_type")
        if requirements_present:
            raise _invalid("operation 'rerank' forbids requirements")
        if "max_output_tokens" in limits:
            raise _invalid("operation 'rerank' forbids limits.max_output_tokens")
        if preferred_group != "reranker":
            raise _invalid("operation 'rerank' requires preferred_group 'reranker'")

    return {
        "schema_version": SCHEMA_VERSION,
        "request_id": headers["request_id"],
        "task_id": headers["task_id"],
        "agent_id": headers["agent_id"],
        "operation": operation,
        "task_type": task_type,
        "routing_strategy": strategy,
        "preferred_group": preferred_group,
        "output_mode": output_mode,
        "capabilities": list(capabilities),
        "timeout_ms": limits["timeout_ms"],
        "max_output_tokens": max_output_tokens,
        "max_inference_attempts": max_inference_attempts,
        "local_only": local_only,
        "persist_content": persist_content,
        "parent_request_id": headers.get("parent_request_id"),
        "workflow_id": headers.get("workflow_id"),
        "workflow_step_id": headers.get("workflow_step_id"),
    }


def _validate_payload(payload: dict) -> dict:
    payload = _require_dict(payload, "payload")
    _reject_unknown(payload, _PAYLOAD_FIELDS, "payload")
    messages = payload.get("messages", [])
    if not isinstance(messages, list):
        raise _invalid("payload.messages must be a list")
    for message in messages:
        message = _require_dict(message, "payload.messages[]")
        _reject_unknown(message, _MESSAGE_FIELDS, "payload.messages[]")
        if not isinstance(message.get("role"), str) or not message["role"]:
            raise _invalid("payload.messages[].role must be a non-empty string")
        if not isinstance(message.get("content"), str):
            raise _invalid("payload.messages[].content must be a string")
    schema = payload.get("response_schema")
    if schema is not None:
        schema = _require_dict(schema, "payload.response_schema")
        if "properties" in schema and not isinstance(schema["properties"], dict):
            raise _invalid("response_schema.properties must be an object")
        if "required" in schema:
            if not isinstance(schema["required"], list) or not all(
                isinstance(item, str) for item in schema["required"]
            ):
                raise _invalid("response_schema.required must be a list of strings")
        if "additionalProperties" in schema and not isinstance(
            schema["additionalProperties"], bool
        ):
            raise _invalid("response_schema.additionalProperties must be a boolean")
        if "type" in schema and not isinstance(schema["type"], str):
            raise _invalid("response_schema.type must be a string")
    if "texts" in payload and (
        not isinstance(payload["texts"], list)
        or not all(isinstance(t, str) for t in payload["texts"])
    ):
        raise _invalid("payload.texts must be a list of strings")
    if "input" in payload and not isinstance(payload["input"], str):
        raise _invalid("payload.input must be a string")
    if "query" in payload and not isinstance(payload["query"], str):
        raise _invalid("payload.query must be a string")
    if "documents" in payload and not isinstance(payload["documents"], list):
        raise _invalid("payload.documents must be a list")
    return payload


def validate_request(request: dict) -> ValidatedRequest:
    """Validate a full request ({headers, payload} or headers directly).

    Returns a ValidatedRequest on success, raises GatewayError with code
    ``invalid_request`` otherwise. Shape only — never authorization.
    """
    if not isinstance(request, dict):
        raise _invalid("request must be an object")
    if "headers" in request or "payload" in request:
        _reject_unknown(request, {"headers", "payload"}, "request")
        headers = request.get("headers", {})
        payload = request.get("payload", {})
    else:
        headers = request
        payload = {}
    checked = _validate_headers(headers)
    checked_payload = _validate_payload(payload)
    return ValidatedRequest(
        messages=list(checked_payload.get("messages", [])),
        response_schema=checked_payload.get("response_schema"),
        payload=dict(checked_payload),
        **checked,
    )


def validate_headers(headers: dict) -> ValidatedRequest:
    """Validate headers alone (empty payload). See validate_request."""
    checked = _validate_headers(headers)
    return ValidatedRequest(messages=[], response_schema=None, payload={}, **checked)
