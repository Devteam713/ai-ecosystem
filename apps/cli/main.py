"""CLI: submit a task, check its status, run the example request.

Tasks persist in the shared data directory (see core/store; override
with ``AI_ECOSYSTEM_DATA_DIR``), so ``status`` works across CLI
invocations and the dashboard reads the same records.

There is no demo/fake mode. Every gateway call goes to the real
registry (Ollama by default, OpenAI-compatible or a provider backend
— OpenAI, Grok, Anthropic — when configured). If no backend is
reachable, the command fails cleanly with ``adapter_not_configured``
and instructions — it never prints fabricated model output.
"""

from __future__ import annotations

import argparse
import json
import os
import sys

if __package__ in (None, ""):
    sys.path.insert(
        0, os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
    )

from apps.api.app import TaskAPI, create_api  # noqa: E402
from core.model_gateway.contracts import GatewayError  # noqa: E402
from core.store.store import TaskStore  # noqa: E402

EXAMPLE_REQUEST = {
    "headers": {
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
    },
    "payload": {
        "messages": [{"role": "user", "content": "Extract the project name from: Project Atlas."}],
        "response_schema": {
            "type": "object",
            "properties": {"project": {"type": "string"}},
            "required": ["project"],
            "additionalProperties": False,
        },
    },
}

BACKEND_INSTRUCTIONS = (
    "No model backend is configured or reachable (adapter_not_configured).\n"
    "To run this command for real, do one of:\n"
    "  1. Start local Ollama: `ollama serve`, then `ollama pull <model>`,\n"
    "     and set the `model` field for the matching deployment in\n"
    "     configs/models.yaml to the model you pulled.\n"
    "  2. Use an OpenAI-compatible backend: set OPENAI_COMPATIBLE_BASE_URL\n"
    "     and OPENAI_COMPATIBLE_API_KEY in the environment, and set the\n"
    "     `model` field of the remote deployment in configs/models.yaml\n"
    "     to a model that backend serves.\n"
    "  3. Use a provider backend: set OPENAI_API_KEY (OpenAI), XAI_API_KEY\n"
    "     (Grok), or ANTHROPIC_API_KEY (Claude) in the environment, and\n"
    "     set the `model` field of the matching remote deployment in\n"
    "     configs/models.yaml to a model that provider serves.\n"
    "No output was fabricated."
)


def _config_dir() -> str:
    here = os.path.dirname(os.path.abspath(__file__))
    return os.path.normpath(os.path.join(here, "..", "..", "configs"))


def _build_api() -> TaskAPI:
    return create_api(_config_dir())


def _build_request(args) -> dict:
    headers: dict = {
        "schema_version": "1.0",
        "request_id": args.request_id,
        "task_id": args.task_id,
        "agent_id": args.agent_id,
        "operation": args.operation,
        "routing": {"strategy": args.strategy},
        "limits": {
            "timeout_ms": args.timeout_ms,
            "max_output_tokens": args.max_output_tokens,
            "max_inference_attempts": args.attempts,
        },
        "privacy": {"local_only": args.local_only, "persist_content": False},
    }
    if args.preferred_group:
        headers["routing"]["preferred_group"] = args.preferred_group
    if args.operation == "generate":
        headers["task_type"] = args.task_type
        headers["requirements"] = {
            "output_mode": args.output_mode,
            "capabilities": list(args.capability or []),
        }
    else:
        headers["limits"] = {"timeout_ms": args.timeout_ms}
    payload: dict = {"messages": [{"role": "user", "content": args.message}]}
    return {"headers": headers, "payload": payload}


def _print_record(record) -> None:
    print(json.dumps(record.to_dict(), indent=2, sort_keys=True, default=str))


def cmd_demo(args) -> int:
    api = _build_api()
    try:
        record = api.submit(EXAMPLE_REQUEST)
    except GatewayError as error:
        if error.code == "adapter_not_configured":
            print(BACKEND_INSTRUCTIONS)
            return 2
        raise
    if record.status == "failed" and record.error_code == "adapter_not_configured":
        print(BACKEND_INSTRUCTIONS)
        return 2
    _print_record(record)
    return 0 if record.status in ("completed", "awaiting_review") else 1


def cmd_submit(args) -> int:
    api = _build_api()
    request = _build_request(args)
    record = api.submit(request)
    if record.status == "failed" and record.error_code == "adapter_not_configured":
        print(BACKEND_INSTRUCTIONS)
        return 2
    _print_record(record)
    return 0 if record.status in ("completed", "awaiting_review") else 1


def cmd_status(args) -> int:
    store = TaskStore()
    stored = store.get(args.task_id)
    if stored is None:
        print(f"task not found: {args.task_id}")
        return 1
    print(json.dumps(stored, indent=2, sort_keys=True, default=str))
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="ai-ecosystem", description="ai-ecosystem CLI")
    sub = parser.add_subparsers(dest="command", required=True)

    demo = sub.add_parser("demo", help="Run the example extract request against a real backend")
    demo.set_defaults(func=cmd_demo)

    submit = sub.add_parser("submit", help="Submit a task through the gateway")
    submit.add_argument("--task-id", default="task-cli-001")
    submit.add_argument("--request-id", default="req-cli-001")
    submit.add_argument("--agent-id", default="knowledge_agent")
    submit.add_argument("--operation", default="generate", choices=["generate", "embed", "rerank"])
    submit.add_argument("--task-type", default="extract")
    submit.add_argument("--strategy", default="policy_default")
    submit.add_argument("--preferred-group", default=None)
    submit.add_argument("--output-mode", default="text", choices=["text", "json_schema", "tool_calls"])
    submit.add_argument("--capability", action="append", default=None)
    submit.add_argument("--message", default="Project Atlas.")
    submit.add_argument("--timeout-ms", type=int, default=10000)
    submit.add_argument("--max-output-tokens", type=int, default=128)
    submit.add_argument("--attempts", type=int, default=2)
    submit.add_argument(
        "--local-only",
        dest="local_only",
        action=argparse.BooleanOptionalAction,
        default=True,
    )
    submit.set_defaults(func=cmd_submit)

    status = sub.add_parser("status", help="Show a stored task record")
    status.add_argument("--task-id", required=True)
    status.set_defaults(func=cmd_status)
    return parser


def main(argv=None) -> int:
    args = build_parser().parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
