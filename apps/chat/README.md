# Chat

Phase 1 chat surface for the Sentenial-X fold-in. Standard library
only. Run it with:

```
python3 -m apps.chat.server --port 8001
```

It binds 127.0.0.1 by default and has no authentication — keep it
localhost-only, like the dashboard.

Each turn is submitted to TaskAPI (never straight to a provider), so
it inherits gateway screening, policy, review holds, and telemetry.
Conversation state lives in `memory/sessions/` (one JSON file per
session under `sessions/` in the shared data dir); per-turn metadata
(task id, status, optional skill) lives in `chat_turns.json` in the
same data dir. The agent's system prompt and defaults live in
`configs/agents/chat.yaml`.

Endpoints:

- `GET /` — minimal chat page.
- `POST /chat` — JSON `{session_id, message, skill?}`. Answers with
  the turn: `status` completed / awaiting_review / failed, `reply`
  (only for a completed turn with real output), and for a held turn
  `review_actions` pointing at the dashboard's release/reject
  endpoints. A failed turn (no backend, provider error) answers
  503/502 with the real `error_code` and no reply — never a
  fabricated one.
- `GET /chat/<session_id>` — session messages plus per-turn status.
  A held turn shows no output until a reviewer releases it in the
  dashboard; after release, the next GET materializes the released
  output into the session messages. A rejected turn stays rejected
  with no output.
- `GET /health` — liveness only.

Two deliberate choices:

- `configs/agents/chat.yaml` sets `persist_content: true`. With
  false, TaskAPI redacts the stored result, permanently dropping a
  held turn's output, so a released turn could never become visible
  via the status endpoint. Session history already persists
  conversation content, so true is consistent here.
- The optional `skill` field is recorded as chat turn metadata and
  is NOT injected into the gateway request: the gateway contract
  rejects unknown header/payload fields, so injecting it would fail
  the turn.

## Chat -> cyber dispatch wiring

When the service is constructed with a cyber agent (the server builds
one by default from `configs/agents/authorizations.yaml`), a turn
naming a known cyber skill is routed at the chat-service layer — from
the turn metadata, never from gateway headers — to
`CyberAgent.dispatch`, with optional `skill_params` from the POST
body supplying skill arguments (a URL found in the message is also
picked up as `url`/`target`/`host`). The turn's result or refusal is
appended to the session and written to the shared task store, so it
shows up in the dashboard's task views like a model turn. Routing
order: gateway policy rule first (`GatewayPolicy.
check_cyber_skill_request`, network skills only), then the agent's
own authorization gate inside dispatch, which is authoritative. The
chat layer never bypasses, weakens, or re-implements the gate, and
chat text can never grant authorization: a skill turn with no
covering, unexpired config entry is refused, and the refusal itself
is the turn's reply in chat (status `refused`). A turn with no cyber
agent configured, or naming an unknown skill, takes the model path
unchanged; an unknown skill name executes nothing locally. Skill
params are never persisted to the task store.
