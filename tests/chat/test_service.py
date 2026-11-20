"""Chat service tests: turns through TaskAPI, holds, clean failures.

The gateway is stubbed locally (no network); TaskAPI, SessionStore,
and ChatService are all real. No reply is ever fabricated: the only
assistant messages in a session come from a real completed result.
"""

import json
import os
import sys
import tempfile
import unittest

sys.path.insert(
    0,
    os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..")),
)

from apps.api.app import TaskAPI
from apps.chat.service import (
    MAX_HISTORY_MESSAGES,
    ChatService,
    load_chat_config,
)
from core.events.events import EventEmitter
from core.model_gateway.contracts import GatewayError
from core.store.store import TaskStore
from memory.sessions.sessions import SessionStore


class StubGateway:
    """Local stub: returns a configured result or raises GatewayError."""

    def __init__(self, behaviour):
        self.behaviour = behaviour
        self.requests = []

    def infer(self, request):
        self.requests.append(request)
        result = self.behaviour(request)
        if isinstance(result, Exception):
            raise result
        return result


def _success_result(output="hello back"):
    return {
        "output": output,
        "screened": {"flagged": False, "reasons": []},
        "alethia": {"decision": {"decision": "allow"}},
    }


def _held_result(output="held output must stay hidden"):
    return {
        "output": output,
        "screened": {"flagged": True, "reasons": ["test_flag"]},
        "alethia": {"decision": {"decision": "flag_for_review"}},
    }


def _make_service(tmp, behaviour, config=None):
    gateway = StubGateway(behaviour)
    api = TaskAPI(
        gateway,
        emitter=EventEmitter(jsonl_path=os.path.join(tmp, "events.jsonl")),
        store=TaskStore(tmp),
    )
    sessions = SessionStore(tmp)
    service = ChatService(api, sessions, config=config, data_dir=tmp)
    return service, api, gateway


class ChatConfigTests(unittest.TestCase):
    def test_shipped_chat_config(self):
        config = load_chat_config()
        self.assertEqual(config["agent_id"], "chat_agent")
        self.assertEqual(config["default_operation"], "generate")
        self.assertEqual(config["default_task_type"], "answer_grounded")
        self.assertEqual(config["preferred_group"], "fast_general")
        self.assertTrue(config["local_only"])
        # True deliberately: with false, TaskAPI redaction would drop a
        # held turn's output, so a released turn could never be shown.
        self.assertTrue(config["persist_content"])
        self.assertTrue(config["system_prompt"])

    def test_unknown_config_key_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "chat.yaml")
            with open(path, "w") as handle:
                handle.write("agent:\n  agent_id: chat_agent\n  bogus: 1\n")
            with self.assertRaises(ValueError):
                load_chat_config(path)


class ChatServiceTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)

    def test_completed_turn_appends_assistant_and_persists(self):
        service, api, _ = _make_service(
            self.tmp.name, lambda req: _success_result()
        )
        turn = service.post_turn("chat-001", "hello")
        self.assertEqual(turn["status"], "completed")
        self.assertEqual(turn["reply"], "hello back")
        self.assertFalse(turn["held_for_review"])
        session = service.get_session("chat-001")
        self.assertEqual(
            session["messages"],
            [
                {"role": "user", "content": "hello"},
                {"role": "assistant", "content": "hello back"},
            ],
        )
        self.assertEqual(session["turns"][0]["status"], "completed")
        # A fresh store over the same data dir sees the same session.
        fresh_sessions = SessionStore(self.tmp.name)
        self.assertEqual(
            fresh_sessions.get("chat-001")["messages"], session["messages"]
        )
        self.assertIsNotNone(api.status(turn["task_id"]))

    def test_request_uses_chat_config_and_history_cap(self):
        service, _, gateway = _make_service(
            self.tmp.name, lambda req: _success_result(), config=load_chat_config()
        )
        # History as post_turn passes it: prior messages plus the
        # current user message already appended.
        history = [
            {"role": "user" if i % 2 == 0 else "assistant", "content": f"m{i}"}
            for i in range(40)
        ] + [{"role": "user", "content": "current"}]
        request = service.build_request("current", history)
        headers = request["headers"]
        self.assertEqual(headers["agent_id"], "chat_agent")
        self.assertEqual(headers["operation"], "generate")
        self.assertEqual(headers["task_type"], "answer_grounded")
        self.assertEqual(headers["routing"]["preferred_group"], "fast_general")
        self.assertTrue(headers["privacy"]["local_only"])
        self.assertTrue(headers["privacy"]["persist_content"])
        # System prompt + last 30 history messages (cap, not all 40).
        messages = request["payload"]["messages"]
        self.assertEqual(messages[0]["role"], "system")
        self.assertEqual(len(messages) - 1, MAX_HISTORY_MESSAGES)
        self.assertEqual(messages[-1], {"role": "user", "content": "current"})

    def test_history_cap_without_system_prompt(self):
        config = load_chat_config()
        config["system_prompt"] = ""
        service, _, _ = _make_service(
            self.tmp.name, lambda req: _success_result(), config=config
        )
        history = [{"role": "user", "content": f"m{i}"} for i in range(50)]
        request = service.build_request("current", history)
        self.assertEqual(len(request["payload"]["messages"]), MAX_HISTORY_MESSAGES)

    def test_many_turns_cap_history_sent(self):
        service, _, gateway = _make_service(
            self.tmp.name, lambda req: _success_result()
        )
        for i in range(20):
            service.post_turn("chat-cap", f"turn {i}")
        service.post_turn("chat-cap", "final turn")
        last = gateway.requests[-1]["payload"]["messages"]
        history = [m for m in last if m["role"] != "system"]
        self.assertEqual(len(history), MAX_HISTORY_MESSAGES)
        self.assertEqual(history[-1]["content"], "final turn")

    def test_held_turn_reports_held_and_hides_output_until_released(self):
        service, api, _ = _make_service(
            self.tmp.name, lambda req: _held_result()
        )
        turn = service.post_turn("chat-held", "suspicious turn")
        self.assertEqual(turn["status"], "awaiting_review")
        self.assertTrue(turn["held_for_review"])
        self.assertIsNone(turn["reply"])
        self.assertEqual(
            turn["review_actions"]["release"],
            f"/tasks/{turn['task_id']}/release",
        )
        self.assertEqual(
            turn["review_actions"]["reject"],
            f"/tasks/{turn['task_id']}/reject",
        )
        session = service.get_session("chat-held")
        self.assertEqual(session["turns"][0]["status"], "awaiting_review")
        self.assertIsNone(session["turns"][0]["output"])
        # No assistant message, and the held output is nowhere in chat.
        self.assertEqual(
            session["messages"], [{"role": "user", "content": "suspicious turn"}]
        )
        self.assertNotIn("held output must stay hidden", json.dumps(session))
        # Dashboard-equivalent release, then the output becomes visible.
        released = api.release(turn["task_id"])
        self.assertEqual(released.status, "completed")
        session = service.get_session("chat-held")
        self.assertEqual(session["turns"][0]["status"], "completed")
        self.assertEqual(
            session["turns"][0]["output"], "held output must stay hidden"
        )
        self.assertIn(
            {"role": "assistant", "content": "held output must stay hidden"},
            session["messages"],
        )
        # A second GET does not duplicate the released reply.
        session = service.get_session("chat-held")
        assistants = [m for m in session["messages"] if m["role"] == "assistant"]
        self.assertEqual(len(assistants), 1)

    def test_rejected_turn_reports_rejected_and_shows_no_output(self):
        service, api, _ = _make_service(
            self.tmp.name, lambda req: _held_result()
        )
        turn = service.post_turn("chat-rej", "suspicious turn")
        rejected = api.reject(turn["task_id"])
        self.assertEqual(rejected.status, "rejected")
        session = service.get_session("chat-rej")
        self.assertEqual(session["turns"][0]["status"], "rejected")
        self.assertIsNone(session["turns"][0]["output"])
        self.assertEqual(
            session["messages"], [{"role": "user", "content": "suspicious turn"}]
        )

    def test_no_backend_surfaces_clean_error_and_no_fake_reply(self):
        service, _, _ = _make_service(
            self.tmp.name,
            lambda req: GatewayError("adapter_not_configured", "no backend"),
        )
        turn = service.post_turn("chat-nobackend", "hello?")
        self.assertEqual(turn["status"], "failed")
        self.assertEqual(turn["error_code"], "adapter_not_configured")
        self.assertIsNone(turn["reply"])
        session = service.get_session("chat-nobackend")
        self.assertEqual(session["turns"][0]["status"], "failed")
        self.assertEqual(
            session["messages"], [{"role": "user", "content": "hello?"}]
        )

    def test_provider_error_surfaces_and_no_fake_reply(self):
        service, _, _ = _make_service(
            self.tmp.name,
            lambda req: GatewayError("provider_error", "upstream refused"),
        )
        turn = service.post_turn("chat-perr", "hello?")
        self.assertEqual(turn["status"], "failed")
        self.assertEqual(turn["error_code"], "provider_error")
        self.assertIsNone(turn["reply"])

    def test_skill_field_recorded_but_not_sent_to_gateway(self):
        service, _, gateway = _make_service(
            self.tmp.name, lambda req: _success_result()
        )
        turn = service.post_turn("chat-skill", "scan this", skill="passive_recon")
        self.assertEqual(turn["skill"], "passive_recon")
        self.assertNotIn("passive_recon", json.dumps(gateway.requests[-1]))
        session = service.get_session("chat-skill")
        self.assertEqual(session["turns"][0]["skill"], "passive_recon")

    def test_validation_rejects_empty_message_bad_session_and_skill(self):
        service, _, _ = _make_service(
            self.tmp.name, lambda req: _success_result()
        )
        with self.assertRaises(ValueError):
            service.post_turn("chat-001", "   ")
        with self.assertRaises(ValueError):
            service.post_turn("../escape", "hi")
        with self.assertRaises(ValueError):
            service.post_turn("chat-001", "hi", skill=42)

    def test_unknown_session_is_none(self):
        service, _, _ = _make_service(
            self.tmp.name, lambda req: _success_result()
        )
        self.assertIsNone(service.get_session("chat-nope"))


if __name__ == "__main__":
    unittest.main()
