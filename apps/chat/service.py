"""Chat service: turns over TaskAPI, backed by SessionStore.

Flow for one turn (see the fold-in plan, Phase 1)::

    chat turn -> TaskAPI.submit() -> gateway -> backend adapter -> result

Rules enforced here, not by politeness:

- The user message is appended to the SessionStore first, so the
  conversation survives a failed or held turn.
- At most the last ``MAX_HISTORY_MESSAGES`` (30) session messages are
  sent per request, mirroring the old Flask app's cap, to bound spend.
  The configured system prompt is sent ahead of that history; it is
  not counted as history.
- A held turn (TaskAPI status ``awaiting_review``) produces NO reply:
  the chat reports it as held and points at the dashboard's existing
  release/reject actions. The held output is withheld from the chat
  until a reviewer releases it, even though the task record holds it.
  A released turn's output is then materialized into the session on
  the next ``get_session`` call, so it becomes visible in messages.
- A failed turn (no backend, provider error, ...) surfaces the real
  ``error_code``/``error_message`` and ``reply=None``. Nothing is ever
  invented to fill the gap.
- ``persist_content`` comes from the chat agent config. The shipped
  config sets it true deliberately: with false, TaskAPI redacts the
  stored result, permanently dropping a held turn's output, so a
  released turn could never become visible via the status endpoint.
  Session history already persists conversation content, so true is
  consistent for a chat surface.

Skill routing (chat -> cyber dispatch): an optional ``skill`` field
on a turn is accepted, validated as a string, and recorded in the
chat turn metadata (returned by ``post_turn``/``get_session`` and
persisted to ``chat_turns.json`` in the data dir). It is NOT injected
into the gateway request — the gateway contract rejects unknown
header/payload fields, so injecting it would fail the turn.

When this service was constructed with a cyber agent
(``cyber_agent=``) and the skill names a known cyber skill, the turn
is routed at this layer — from the recorded turn metadata, never
from gateway headers — to ``CyberAgent.dispatch``: the skill runs
locally, and its result (or its refusal) is recorded in the session
and in the shared task store as the turn's reply, so the turn is
visible in the dashboard's task views exactly like a model turn.
Before dispatch, the gateway policy rule
(``GatewayPolicy.check_cyber_skill_request``) is consulted for
network skills as defense in depth; the agent's own authorization
gate then re-checks, and it is the gate that ultimately decides —
this layer never bypasses, weakens, or re-implements it, and chat
text can never grant authorization. A refused skill turn surfaces
the refusal plainly as the turn's reply (status ``refused``). When
no cyber agent is configured, or the skill names no known cyber
skill, the turn falls back to the model path unchanged (this is
what keeps the Phase 1 behaviour for a bare ``skill`` metadata
field); an unknown skill name never executes anything locally.
"""

from __future__ import annotations

import json
import os
import re
import time
import uuid
from urllib.parse import urlparse

from agents._common import make_request
from core.model_gateway.yaml_subset import load_yaml_file
from core.store.store import atomic_write_json, read_json

MAX_HISTORY_MESSAGES = 30

_SESSION_ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._:-]*$")

_DEFAULT_CONFIG = {
    "agent_id": "chat_agent",
    "system_prompt": "",
    "default_operation": "generate",
    "default_task_type": "answer_grounded",
    "preferred_group": "fast_general",
    "local_only": True,
    "persist_content": True,
}


def _default_config_path() -> str:
    here = os.path.dirname(os.path.abspath(__file__))
    return os.path.normpath(
        os.path.join(here, "..", "..", "configs", "agents", "chat.yaml")
    )


def load_chat_config(path: str | None = None) -> dict:
    """Load the chat agent config (same shape as configs/agents/*.yaml).

    ``path=None`` loads the shipped ``configs/agents/chat.yaml`` when it
    exists and falls back to built-in defaults otherwise. An explicitly
    given path must exist and must parse to an ``agent:`` mapping.
    """
    config = dict(_DEFAULT_CONFIG)
    resolved = path or _default_config_path()
    if path is None and not os.path.exists(resolved):
        return config
    data = load_yaml_file(resolved)
    if not isinstance(data, dict):
        raise ValueError(f"chat config {resolved!r} must be a mapping")
    agent = data.get("agent")
    if agent is None:
        if path is not None:
            raise ValueError(f"chat config {resolved!r} has no 'agent:' section")
        return config
    if not isinstance(agent, dict):
        raise ValueError(f"chat config {resolved!r} 'agent' must be a mapping")
    for key, value in agent.items():
        if key not in _DEFAULT_CONFIG:
            raise ValueError(f"unknown chat config key {key!r}")
        config[key] = value
    if not isinstance(config["agent_id"], str) or not config["agent_id"]:
        raise ValueError("chat config agent_id must be a non-empty string")
    if not isinstance(config["system_prompt"], str):
        raise ValueError("chat config system_prompt must be a string")
    if not isinstance(config["local_only"], bool):
        raise ValueError("chat config local_only must be a boolean")
    if not isinstance(config["persist_content"], bool):
        raise ValueError("chat config persist_content must be a boolean")
    return config


def _output_text(result) -> str | None:
    if result is None:
        return None
    output = result.get("output") if isinstance(result, dict) else None
    if output is None:
        return None
    if isinstance(output, str):
        return output
    return json.dumps(output, sort_keys=True)


class ChatService:
    """One chat surface over a TaskAPI instance and a SessionStore.

    ``api`` and ``sessions`` are injected (the server builds the real
    ones via ``apps.api.app.create_api``); tests inject a TaskAPI wired
    to a stub gateway. The service never calls a provider directly.
    """

    def __init__(
        self,
        api,
        sessions,
        config: dict | None = None,
        data_dir: str | None = None,
        cyber_agent=None,
    ) -> None:
        self.api = api
        self.sessions = sessions
        self.config = dict(_DEFAULT_CONFIG)
        if config:
            self.config.update(config)
        # Optional cyber agent for skill-turn routing. When None, skill
        # turns fall back to the model path (Phase 1 behaviour). The
        # known-skill set is resolved once here so a broken cyber
        # import fails closed (skill turns fail) instead of silently
        # falling back to chat for a name that should have dispatched.
        self.cyber_agent = cyber_agent
        self._cyber_skills: frozenset | None = None
        if cyber_agent is not None:
            try:
                from agents.cyber.agent import SKILLS

                self._cyber_skills = frozenset(SKILLS)
            except Exception:
                self._cyber_skills = None
        self.data_dir = None
        if data_dir:
            self.data_dir = os.path.abspath(data_dir)
        elif getattr(sessions, "data_dir", None):
            self.data_dir = sessions.data_dir
        elif getattr(api, "store", None) is not None and getattr(
            api.store, "data_dir", None
        ):
            self.data_dir = api.store.data_dir
        self._turns: dict[str, dict] = {}
        self._turn_order: list[str] = []
        self._load_turns()

    # -- turn metadata (skill hook lives here) ------------------------
    @property
    def _turns_path(self) -> str | None:
        if self.data_dir is None:
            return None
        return os.path.join(self.data_dir, "chat_turns.json")

    def _load_turns(self) -> None:
        path = self._turns_path
        if path is None:
            return
        data = read_json(path, None)
        if not isinstance(data, dict):
            return
        for turn in data.get("turns", []):
            if isinstance(turn, dict) and turn.get("task_id"):
                self._turns[turn["task_id"]] = turn
                self._turn_order.append(turn["task_id"])

    def _save_turns(self) -> None:
        path = self._turns_path
        if path is None:
            return
        turns = [self._turns[task_id] for task_id in self._turn_order]
        atomic_write_json(path, {"turns": turns})

    def _record_turn(self, session_id: str, task_id: str, skill) -> dict:
        turn = {
            "session_id": session_id,
            "task_id": task_id,
            "status": "running",
            "skill": skill,
            "error_code": None,
            "error_message": None,
            "assistant_appended": False,
        }
        self._turns[task_id] = turn
        self._turn_order.append(task_id)
        self._save_turns()
        return turn

    # -- request building ----------------------------------------------
    def build_request(self, message: str, history: list[dict]) -> dict:
        """Build the gateway request for a turn.

        ``history`` is the session's messages (user + assistant) with
        the current user message already included. Only the last
        ``MAX_HISTORY_MESSAGES`` are sent; the system prompt, when
        configured, is prepended and is not counted against the cap.
        """
        request = make_request(
            self.config["agent_id"],
            self.config["default_operation"],
            self.config["default_task_type"],
            message,
            preferred_group=self.config["preferred_group"],
            local_only=self.config["local_only"],
        )
        request["headers"]["privacy"]["persist_content"] = bool(
            self.config["persist_content"]
        )
        capped = list(history[-MAX_HISTORY_MESSAGES:])
        messages = [
            {"role": m.get("role"), "content": m.get("content")} for m in capped
        ]
        if self.config["system_prompt"]:
            messages = [
                {"role": "system", "content": self.config["system_prompt"]}
            ] + messages
        request["payload"]["messages"] = messages
        return request

    # -- skill dispatch (chat -> cyber) ---------------------------------
    _URL_RE = re.compile(r"https?://[^\s\"'<>]+")

    @staticmethod
    def _skill_target(params: dict) -> str:
        for key in ("target", "url", "host"):
            if params.get(key):
                return str(params[key])
        return ""

    def _derive_skill_params(
        self, message: str, skill_params: dict | None
    ) -> dict:
        """Base params for a skill turn: message text plus any URL in it.

        An explicit ``skill_params`` mapping wins over derived values.
        Only ``target``/``url``/``host`` steer the authorization gate;
        any other param keys (including anything claiming permission
        in chat text) are ignored by the gate by construction.
        """
        params: dict = {"text": message}
        match = self._URL_RE.search(message or "")
        if match:
            url = match.group(0).rstrip(".,;:!?")
            params["url"] = url
            params["target"] = url
            host = urlparse(url).hostname
            if host:
                params["host"] = host
        if skill_params:
            params.update(skill_params)
        return params

    @staticmethod
    def _render_skill_result(skill: str, result: dict) -> str:
        if result.get("status") == "completed":
            data = result.get("data")
            if isinstance(data, str):
                return f"Skill '{skill}' completed:\n{data}"
            return f"Skill '{skill}' completed:\n" + json.dumps(
                data, sort_keys=True, default=str
            )
        return result.get("reason") or f"Skill '{skill}' did not complete."

    def _emit(self, task_id: str, event_type: str) -> None:
        emitter = getattr(self.api, "emitter", None)
        if emitter is None:
            return
        try:
            emitter.emit(task_id, event_type)
        except Exception:
            pass

    def _persist_skill_task(
        self, task_id: str, skill: str, status: str, reply: str | None,
        error_code: str | None, error_message: str | None,
        dispatch_result: dict,
    ) -> None:
        """Write a skill turn into the shared task store.

        This is what makes a skill turn visible in the dashboard's
        task list and task detail views: the dashboard reads exactly
        this store. The stored request carries the skill name in its
        headers (never gateway headers — this record never goes
        through the gateway); skill params are deliberately NOT
        stored, so nothing a turn carried (e.g. a pasted credential
        string in params) can leak into the task store.
        """
        store = getattr(self.api, "store", None)
        if store is None:
            return
        record = {
            "task_id": task_id,
            "status": status,
            "request": {
                "headers": {
                    "schema_version": "1.0",
                    "task_id": task_id,
                    "agent_id": self.config["agent_id"],
                    "operation": "skill_dispatch",
                    "skill": skill,
                },
                "payload": None,
            },
            "result": (
                {
                    "output": reply,
                    "skill": skill,
                    "skill_status": dispatch_result.get("status"),
                }
                if reply is not None
                else None
            ),
            "error_code": error_code,
            "error_message": error_message,
            "created_at": time.time(),
            "skill": skill,
        }
        store.put(record)

    def _post_skill_turn(
        self, session_id: str, message: str, skill: str,
        skill_params: dict | None,
    ) -> dict:
        """Route one skill turn to CyberAgent.dispatch. Fail-closed.

        Policy first (gateway policy rule, network skills only), then
        the agent gate inside dispatch, which is authoritative. A
        policy refusal is surfaced exactly like a dispatch refusal:
        the skill module is never called.
        """
        task_id = f"task-{uuid.uuid4().hex[:12]}"
        turn = self._record_turn(session_id, task_id, skill)
        params = self._derive_skill_params(message, skill_params)
        self._emit(task_id, "submitted")
        dispatch_result: dict
        if self._cyber_skills is None:
            dispatch_result = {
                "skill": skill,
                "status": "error",
                "reason": "skill_error: cyber skill registry unavailable",
                "data": None,
            }
        else:
            try:
                from core.model_gateway.policy import GatewayPolicy

                GatewayPolicy().check_cyber_skill_request(
                    skill,
                    self._skill_target(params),
                    getattr(self.cyber_agent, "authorization_store", None),
                )
            except Exception as exc:  # GatewayError: policy refusal
                dispatch_result = {
                    "skill": skill,
                    "status": "refused",
                    "reason": getattr(exc, "message", None) or str(exc),
                    "data": None,
                }
            else:
                dispatch_result = self.cyber_agent.dispatch(skill, params)
        dispatch_status = dispatch_result.get("status")
        if dispatch_status == "completed":
            status, reply = "completed", self._render_skill_result(skill, dispatch_result)
            error_code = error_message = None
            self.sessions.append(session_id, "assistant", reply)
            turn["assistant_appended"] = True
            self._emit(task_id, "completed")
        elif dispatch_status == "refused":
            # The refusal IS the reply: plain, in chat, no execution.
            status = "refused"
            reply = self._render_skill_result(skill, dispatch_result)
            error_code, error_message = "authorization_refused", reply
            self.sessions.append(session_id, "assistant", reply)
            turn["assistant_appended"] = True
            self._emit(task_id, "rejected")
        else:
            status, reply = "failed", None
            error_code = "skill_error"
            error_message = dispatch_result.get("reason") or "skill execution failed"
            self._emit(task_id, "failed")
        turn["status"] = status
        turn["error_code"] = error_code
        turn["error_message"] = error_message
        self._save_turns()
        self._persist_skill_task(
            task_id, skill, status, reply, error_code, error_message,
            dispatch_result,
        )
        return {
            "session_id": session_id,
            "task_id": task_id,
            "status": status,
            "reply": reply,
            "held_for_review": False,
            "error_code": error_code,
            "error_message": error_message,
            "skill": skill,
            "skill_status": dispatch_status,
            "skill_result": dispatch_result,
        }

    # -- turns -----------------------------------------------------------
    def post_turn(
        self, session_id: str, message: str, skill: str | None = None,
        skill_params: dict | None = None,
    ) -> dict:
        """Submit one chat turn. Never invents a reply.

        Returns a turn dict with ``status`` in
        {completed, awaiting_review, failed, refused}, ``reply`` (a
        string only for a completed turn with real output, or for a
        refused skill turn carrying the refusal text, else None),
        and, for a held turn, ``review_actions`` pointing at the
        dashboard's existing release/reject endpoints. ``skill_params``
        (a mapping, when given) supplies skill arguments for a skill
        turn; it is ignored on the model path.
        """
        if (
            not isinstance(session_id, str)
            or not session_id
            or len(session_id) > 128
            or not _SESSION_ID_RE.match(session_id)
        ):
            raise ValueError(
                "session_id must be 1-128 chars matching "
                "[A-Za-z0-9][A-Za-z0-9._:-]*"
            )
        if not isinstance(message, str) or not message.strip():
            raise ValueError("message must be a non-empty string")
        if skill is not None and not isinstance(skill, str):
            raise ValueError("skill must be a string when given")
        if skill_params is not None and not isinstance(skill_params, dict):
            raise ValueError("skill_params must be a mapping when given")
        if self.sessions.get(session_id) is None:
            self.sessions.create(session_id)
        self.sessions.append(session_id, "user", message)
        if skill is not None and self.cyber_agent is not None and (
            self._cyber_skills is None or skill in self._cyber_skills
        ):
            # Known skill -> local dispatch; unresolvable registry ->
            # fail closed inside _post_skill_turn. An unknown skill
            # name falls through to the model path: it executes
            # nothing locally, exactly as in Phase 1.
            return self._post_skill_turn(session_id, message, skill, skill_params)
        history = list(self.sessions.get(session_id)["messages"])
        request = self.build_request(message, history)
        task_id = request["headers"]["task_id"]
        turn = self._record_turn(session_id, task_id, skill)
        record = self.api.submit(request)
        turn["status"] = record.status
        turn["error_code"] = record.error_code
        turn["error_message"] = record.error_message
        reply = None
        if record.status == "completed":
            reply = _output_text(record.result)
            if reply is not None:
                self.sessions.append(session_id, "assistant", reply)
                turn["assistant_appended"] = True
        self._save_turns()
        result = {
            "session_id": session_id,
            "task_id": task_id,
            "status": record.status,
            "reply": reply,
            "held_for_review": record.status == "awaiting_review",
            "error_code": record.error_code,
            "error_message": record.error_message,
            "skill": skill,
        }
        if record.status == "awaiting_review":
            result["review_actions"] = {
                "release": f"/tasks/{task_id}/release",
                "reject": f"/tasks/{task_id}/reject",
                "note": (
                    "This turn is held for review. Release or reject it "
                    "from the dashboard (POST to the release/reject "
                    "action above); once released, its output becomes "
                    "visible via GET /chat/<session_id>."
                ),
            }
        return result

    def get_session(self, session_id: str) -> dict | None:
        """Session messages plus per-turn task status.

        Refreshes each turn's status from TaskAPI (so a dashboard
        release/reject shows up here). A turn that has become
        ``completed`` since it was submitted has its real output
        appended to the session exactly once. Held and rejected turns
        never expose output.
        """
        session = self.sessions.get(session_id)
        if session is None:
            return None
        turns = []
        for task_id in self._turn_order:
            turn = self._turns[task_id]
            if turn["session_id"] != session_id:
                continue
            fresh = None
            if hasattr(self.api, "status"):
                try:
                    fresh = self.api.status(task_id)
                except Exception:
                    fresh = None
            if fresh is not None:
                turn["status"] = fresh.status
                turn["error_code"] = fresh.error_code
                turn["error_message"] = fresh.error_message
                if fresh.status == "completed" and not turn["assistant_appended"]:
                    reply = _output_text(fresh.result)
                    if reply is not None:
                        self.sessions.append(session_id, "assistant", reply)
                        turn["assistant_appended"] = True
            output = None
            if turn["status"] == "completed" and fresh is not None:
                output = _output_text(fresh.result)
            turns.append(
                {
                    "task_id": task_id,
                    "status": turn["status"],
                    "skill": turn["skill"],
                    "error_code": turn["error_code"],
                    "error_message": turn["error_message"],
                    "held_for_review": turn["status"] == "awaiting_review",
                    "output": output,
                }
            )
        self._save_turns()
        return {
            "session_id": session_id,
            "messages": list(session["messages"]),
            "turns": turns,
        }

    def list_sessions(self) -> list[str]:
        return [s["session_id"] for s in self.sessions.list_sessions()]
