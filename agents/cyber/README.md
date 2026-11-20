# Cyber agent

Detection-only, authorization-gated, standard library only. See
`agent.py` for the skill registry and dispatch, `authorization.py`
for the mandatory gate, and each skill module's docstring for its
boundaries.

## Chat -> cyber dispatch wiring

Chat turns reach this agent only through `apps/chat/service.py`:
when a chat turn carries a `skill` field naming a known skill, the
chat service routes it — from the turn's recorded metadata, never
from gateway headers or payloads — to `CyberAgent.dispatch`, with
`skill_params` from the chat POST body (plus any URL found in the
message) as the dispatch params. Model turns without a `skill` field
never reach this agent.

Two independent checks guard every skill turn, in order:

1. The gateway policy rule (`GatewayPolicy.
   check_cyber_skill_request` in `core/model_gateway/policy.py`),
   consulted by the chat service before dispatch, for network skills
   only (recon, probes, hardening, network_scan).
2. The agent's own authorization gate inside `dispatch`, which is
   authoritative and is never bypassed, weakened, or re-implemented
   by the chat layer.

Both checks consult only the config-loaded authorization store
(`configs/agents/authorizations.yaml`): target + scope + expiry.
Chat text, prompt text, and anything inside skill params can never
grant authorization. A refused turn surfaces the refusal plainly as
the chat reply, and the turn is written to the shared task store so
it is visible in the dashboard's task views. Finding reports
persisted via the `report` skill land in `cyber_reports.json` in the
data dir and are listed read-only on the dashboard index.

Wiring the same policy check into `GatewayService.infer` for direct
gateway callers is still open: the gateway service builds its policy
from config files and has no authorization store to consult, and no
model-path gateway request can execute a skill on its own (the
gateway returns text; only `CyberAgent.dispatch` runs skills).
