---
name: tool-use
description: Design and call tools reliably: schemas, validation, retries, and error handling. Use when building or debugging an agent that acts through APIs, databases, or functions.
---

# Tool Use

## Design
- One tool, one job. Name it as verb_noun (`search_orders`, `create_ticket`). Description states when to use it, when not to, and what it returns.
- Strict input schema: typed fields, enums over free text, required vs optional explicit. Validate server-side; never trust model output.
- Return structured, bounded output (IDs, status, key fields) — not raw dumps. Truncate with a note and a way to fetch more.
- Mark read vs write tools. Writes need idempotency keys and, for consequential actions, human approval before execution.

## Calling discipline
- Check preconditions before calling (auth, existence, current state). Verify outcome after writes by reading back.
- On error: read the error, fix the cause, retry once if transient. Rate-limit (429) means stop that scope, not retry harder.
- Never fabricate tool results. If a tool fails, report the failure and what remains undone.
- Secrets go through env/secret manager into the tool, never through model-visible arguments or logs.

## LangChain wiring
Define tools with `@tool` + Pydantic args schemas; bind with `bind_tools`. Trace every call in LangSmith with tool name + outcome (redact secrets/PII from inputs).
