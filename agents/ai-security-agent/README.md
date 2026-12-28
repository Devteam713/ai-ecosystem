# AI Security Agent (`ai-security-agent`)

**Department:** Legal, Risk & Security · **Team:** Cybersecurity Team · **Role:** AI Security Analyst

LLM/agent threat register over a supplied AI inventory, Sentenial-X aligned and fail-closed: prompt-injection exposure, data-egress paths, tool-abuse surface, and shadow-AI inventory, each scored with stated basis. Distinct from ai-ml-engineer (building models).

Defensive/authorized-only, supplied files only, Python 3 stdlib only, no network.
Missing data is `unavailable`, never invented. Secret-shaped values are refused
and never echoed (including argv). All actions are approval-gated: this agent
recommends/drafts, Erik approves exact changes before anything happens.

## Usage

```bash
python3 -m ai_security demo                          # labeled synthetic sample, JSON
python3 -m ai_security analyze path/to/file.json     # supplied file, JSON
python3 -m ai_security analyze path/to/file.json --as-of 2026-12-27
python3 -m unittest discover -s tests -v
```

Exit codes: 0 ok (unavailable items reported in-band), 2 usage/input error
with clean `error: ...` on stderr, no traceback, no secret echo.

## Input schema (supplied JSON)

```json
{"as_of":"2026-12-27","systems":[{"system_id":"AI-001","name":"...","type":"llm|agent|chatbot","owner":"team","approved":true,"shadow":false,"input_source":"customer|internal|web","untrusted_input":true,"data_classes":["pii"],"tools":["send_email"],"egress":["email"],"auth":true,"logging":true,"human_approval":false,"prompt_injection_controls":["tool_allowlist"],"last_reviewed":"2026-12-01","retention":"30d"}]}
```

Gate to real use: Erik supplies a real export in this schema from his own/
authorized systems. Bundled example data is synthetic and labeled.

## Boundaries

- Never: No prompt-injection payloads, jailbreaks, model probing/extraction, or testing third-party AI; no blocking/policy/permission changes — fail-closed recommendations for Erik approval only.
- Hand off: ai-ml-engineer (model building), detection-engineer-agent (AI-abuse detections), grc-compliance-agent (AI governance controls), Erik for policy/blocking approval.
- LangChain tools: `analyze_inventory`, `threat_register`, `shadow_ai_inventory` (see `ai_security/langchain_tools.py`, `SYSTEM_PROMPT.md`).
- Learning: `learning.py` + `LEARNING.md` (feedback-driven adaptation, not ML).

## Honest limits

Output reflects supplied metadata only and inherits its errors; scores are
prioritization aids with stated basis, not proof. See `limits` in JSON output
and `AGENT.md`.
