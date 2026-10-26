"""Unit tests for header contracts (shape validation)."""

import os
import sys
import unittest

sys.path.insert(
    0,
    os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..")),
)

from core.model_gateway.contracts import GatewayError, validate_request


def headers(**overrides):
    base = {
        "schema_version": "1.0",
        "request_id": "req_001",
        "task_id": "task_042",
        "agent_id": "knowledge_agent",
        "operation": "generate",
        "task_type": "extract",
        "routing": {"strategy": "policy_default"},
        "requirements": {"output_mode": "json_schema", "capabilities": ["structured_output"]},
        "limits": {"timeout_ms": 10000, "max_output_tokens": 128, "max_inference_attempts": 2},
        "privacy": {"local_only": True, "persist_content": False},
    }
    base.update(overrides)
    return base


def check(request):
    return validate_request(request)


class ContractTests(unittest.TestCase):
    def test_example_request_validates(self):
        validated = check(
            {
                "headers": headers(),
                "payload": {
                    "messages": [{"role": "user", "content": "Project Atlas."}],
                    "response_schema": {"type": "object", "properties": {"project": {"type": "string"}}},
                },
            }
        )
        self.assertEqual(validated.task_id, "task_042")
        self.assertEqual(validated.output_mode, "json_schema")

    def test_unknown_fields_rejected(self):
        cases = [
            {"headers": headers(extra_top="x"), "payload": {}},
            {"headers": headers(), "payload": {}, "surprise": 1},
            {"headers": headers(routing={"strategy": "policy_default", "bogus": 1}), "payload": {}},
            {
                "headers": headers(
                    requirements={"output_mode": "text", "bogus": 1}
                ),
                "payload": {},
            },
            {
                "headers": headers(
                    limits={"timeout_ms": 1000, "bogus": 1}
                ),
                "payload": {},
            },
        ]
        for request in cases:
            with self.assertRaises(GatewayError) as ctx:
                check(request)
            self.assertEqual(ctx.exception.code, "invalid_request")

    def test_schema_version_and_required_fields(self):
        with self.assertRaises(GatewayError):
            check({"headers": headers(schema_version="2.0"), "payload": {}})
        for missing in ("request_id", "task_id", "agent_id", "operation"):
            partial = headers()
            del partial[missing]
            with self.assertRaises(GatewayError):
                check({"headers": partial, "payload": {}})

    def test_bad_identifiers(self):
        for bad in ("", "-starts-with-dash", "has space", "bad!char", "x" * 129, 42):
            with self.assertRaises(GatewayError):
                check({"headers": headers(request_id=bad), "payload": {}})

    def test_bad_enums(self):
        for field, value in (
            ("operation", "delete"),
            ("task_type", "hack"),
        ):
            with self.assertRaises(GatewayError):
                check({"headers": headers(**{field: value}), "payload": {}})
        with self.assertRaises(GatewayError):
            check(
                {
                    "headers": headers(routing={"strategy": "prefer_magic"}),
                    "payload": {},
                }
            )
        with self.assertRaises(GatewayError):
            check(
                {
                    "headers": headers(routing={"preferred_group": "nowhere"}),
                    "payload": {},
                }
            )

    def test_capability_rules(self):
        with self.assertRaises(GatewayError):
            check(
                {
                    "headers": headers(
                        requirements={
                            "output_mode": "text",
                            "capabilities": ["structured_output", "structured_output"],
                        }
                    ),
                    "payload": {},
                }
            )
        with self.assertRaises(GatewayError):
            check(
                {
                    "headers": headers(
                        requirements={
                            "output_mode": "text",
                            "capabilities": [
                                "structured_output",
                                "tool_calls",
                                "image_input",
                                "audio_input",
                                "structured_output",
                            ],
                        }
                    ),
                    "payload": {},
                }
            )
        with self.assertRaises(GatewayError):
            check(
                {
                    "headers": headers(
                        requirements={"output_mode": "text", "capabilities": ["mind_reading"]}
                    ),
                    "payload": {},
                }
            )

    def test_generate_conditionals(self):
        partial = headers()
        del partial["task_type"]
        with self.assertRaises(GatewayError):
            check({"headers": partial, "payload": {}})
        partial = headers()
        del partial["limits"]["max_output_tokens"]
        with self.assertRaises(GatewayError):
            check({"headers": partial, "payload": {}})
        with self.assertRaises(GatewayError):
            check(
                {
                    "headers": headers(
                        routing={"strategy": "policy_default", "preferred_group": "embedding"}
                    ),
                    "payload": {},
                }
            )

    def test_embed_rerank_conditionals(self):
        base_embed = {
            "schema_version": "1.0",
            "request_id": "req_e",
            "task_id": "task_e",
            "agent_id": "a",
            "operation": "embed",
            "routing": {"strategy": "policy_default", "preferred_group": "embedding"},
            "limits": {"timeout_ms": 5000},
            "privacy": {"local_only": True, "persist_content": False},
        }
        self.assertEqual(check({"headers": base_embed, "payload": {}}).operation, "embed")
        with self.assertRaises(GatewayError):
            check({"headers": {**base_embed, "task_type": "extract"}, "payload": {}})
        with self.assertRaises(GatewayError):
            check(
                {
                    "headers": {**base_embed, "requirements": {"output_mode": "text"}},
                    "payload": {},
                }
            )
        with self.assertRaises(GatewayError):
            check(
                {
                    "headers": {
                        **base_embed,
                        "limits": {"timeout_ms": 5000, "max_output_tokens": 10},
                    },
                    "payload": {},
                }
            )
        with self.assertRaises(GatewayError):
            check(
                {
                    "headers": {
                        **base_embed,
                        "routing": {"strategy": "policy_default", "preferred_group": "reranker"},
                    },
                    "payload": {},
                }
            )

    def test_privacy_types(self):
        with self.assertRaises(GatewayError):
            check(
                {
                    "headers": headers(privacy={"local_only": "yes", "persist_content": False}),
                    "payload": {},
                }
            )


if __name__ == "__main__":
    unittest.main()
