"""Response validation against the caller's declared shape.

- ``output_mode == "json_schema"`` with a ``response_schema``: types,
  required fields, and ``additionalProperties`` are enforced
  (recursively for nested objects and arrays).
- ``output_mode == "tool_calls"``: each tool call must be an object with
  a non-empty string ``name`` and a dict ``arguments``.
- ``output_mode == "text"``: output must be a string.

Failures raise GatewayError ``response_validation_failed``. Validation
never logs or returns request content beyond what the caller supplied.
"""

from __future__ import annotations

import json

from core.model_gateway.contracts import GatewayError, ValidatedRequest

_TYPE_CHECKS = {
    "string": lambda v: isinstance(v, str),
    "integer": lambda v: isinstance(v, int) and not isinstance(v, bool),
    "number": lambda v: (isinstance(v, (int, float)) and not isinstance(v, bool)),
    "boolean": lambda v: isinstance(v, bool),
    "array": lambda v: isinstance(v, list),
    "object": lambda v: isinstance(v, dict),
}


def _fail(message: str) -> GatewayError:
    return GatewayError("response_validation_failed", message)


def _validate_against_schema(value, schema: dict, path: str) -> None:
    if not isinstance(schema, dict):
        raise _fail(f"invalid schema at {path}")
    expected = schema.get("type")
    if expected is not None:
        check = _TYPE_CHECKS.get(expected)
        if check is None:
            raise _fail(f"unsupported schema type {expected!r} at {path}")
        if not check(value):
            raise _fail(f"expected {expected} at {path}")
    if expected == "object" or (expected is None and isinstance(value, dict)):
        properties = schema.get("properties", {})
        if not isinstance(properties, dict):
            raise _fail(f"properties must be an object at {path}")
        for required in schema.get("required", []):
            if required not in value:
                raise _fail(f"missing required field {required!r} at {path}")
        if schema.get("additionalProperties") is False:
            for key in value:
                if key not in properties:
                    raise _fail(f"additional property {key!r} at {path}")
        for key, subschema in properties.items():
            if key in value:
                _validate_against_schema(value[key], subschema, f"{path}.{key}")
    if expected == "array" and "items" in schema:
        for index, item in enumerate(value):
            _validate_against_schema(item, schema["items"], f"{path}[{index}]")


def validate_tool_calls(calls, allowed_tools=None) -> list:
    """Validate a tool-calls list. Returns it unchanged on success.

    ``allowed_tools`` (when not None) is the policy allowlist of tool
    names: a call naming anything else is refused as a tool call
    requesting an undeclared capability.
    """
    if not isinstance(calls, list):
        raise _fail("tool_calls output must be a list")
    for call in calls:
        if not isinstance(call, dict):
            raise _fail("each tool call must be an object")
        if not isinstance(call.get("name"), str) or not call["name"]:
            raise _fail("each tool call requires a non-empty string name")
        if not isinstance(call.get("arguments"), dict):
            raise _fail("each tool call requires dict arguments")
        if allowed_tools is not None and call["name"] not in allowed_tools:
            raise _fail(f"tool call {call['name']!r} is not an allowed tool")
    return calls


def validate_response(output, request: ValidatedRequest, allowed_tools=None):
    """Validate adapter output for this request. Returns output unchanged.

    For tool_calls output, the request must have declared the
    ``tool_calls`` capability; a tool-call response to a request that did
    not declare it is refused as an undeclared-capability tool call.
    """
    # Embed / rerank forbid requirements, so output_mode is meaningless for
    # them; validate by operation instead.
    if request.operation == "embed":
        if not isinstance(output, list):
            raise _fail("embed output must be a list of vectors")
        for vector in output:
            if not isinstance(vector, list) or not all(
                isinstance(v, (int, float)) and not isinstance(v, bool) for v in vector
            ):
                raise _fail("embed output vectors must be lists of numbers")
        return output
    if request.operation == "rerank":
        if not isinstance(output, list):
            raise _fail("rerank output must be a list")
        for item in output:
            if not isinstance(item, dict) or "document" not in item:
                raise _fail("rerank output items require a document")
            if not isinstance(item.get("score"), (int, float)) or isinstance(
                item.get("score"), bool
            ):
                raise _fail("rerank output items require a numeric score")
        return output
    if request.output_mode == "text":
        if not isinstance(output, str):
            raise _fail("text output must be a string")
        return output
    if request.output_mode == "tool_calls":
        if "tool_calls" not in request.capabilities:
            raise _fail("tool_calls output requires the declared tool_calls capability")
        if isinstance(output, dict) and "tool_calls" in output:
            validate_tool_calls(output["tool_calls"], allowed_tools)
            return output
        validate_tool_calls(output, allowed_tools)
        return output
    if request.output_mode == "json_schema":
        value = output
        if isinstance(value, str):
            try:
                value = json.loads(value)
            except ValueError:
                raise _fail("json_schema output must be an object") from None
        if not isinstance(value, dict):
            raise _fail("json_schema output must be an object")
        if request.response_schema is not None:
            _validate_against_schema(value, request.response_schema, "$")
        return value
    raise _fail(f"unsupported output_mode {request.output_mode!r}")
