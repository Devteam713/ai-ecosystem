"""Assessment assembly (SX-02): versioned Alethia input -> output.

Input (``alethia/assessment-input/1.0``): the validated request's own
text fields — message contents plus payload ``input`` / ``texts`` /
``query`` / ``documents`` strings — collected with exactly the same
shape as the heuristic screen collects them. The texts live only in
memory during assessment; they are never stored.

Output (``alethia/assessment/1.0``): the entropy measurement, the trust
vector, and the policy decision, keyed by request/task/agent/operation
for correlation with the SX-01 event/evidence stores. The output
contains aggregate numbers, band labels, and reason codes only — no
input text, token, or substring.
"""

from __future__ import annotations

from core.alethia.decision import AlethiaPolicy, decide
from core.alethia.entropy import measure_texts
from core.alethia.trust import trust_vector

# NOTE: no top-level import of core.model_gateway.screening here. The
# gateway package __init__ eagerly imports the gateway service, which
# imports this module — a top-level screening import would be circular.
# Only assess_texts() screens, and it imports screening lazily.

INPUT_SCHEMA_VERSION = "alethia/assessment-input/1.0"
SCHEMA_VERSION = "alethia/assessment/1.0"


def collect_texts(validated) -> list[str]:
    """Collect screenable text from a validated request (same shape as
    the heuristic screen)."""
    texts: list[str] = []
    for message in validated.messages:
        texts.append(message.get("content", ""))
    payload = validated.payload or {}
    if isinstance(payload.get("input"), str):
        texts.append(payload["input"])
    if isinstance(payload.get("texts"), list):
        texts.extend(t for t in payload["texts"] if isinstance(t, str))
    if isinstance(payload.get("query"), str):
        texts.append(payload["query"])
    if isinstance(payload.get("documents"), list):
        for doc in payload["documents"]:
            if isinstance(doc, str):
                texts.append(doc)
            elif isinstance(doc, dict) and isinstance(doc.get("text"), str):
                texts.append(doc["text"])
    return texts


def assess_texts(texts, policy: AlethiaPolicy | None = None) -> dict:
    """Assess raw texts: entropy + trust + decision, no ids attached."""
    from core.model_gateway.screening import screen_texts  # lazy: see note above

    screened = screen_texts(texts)
    entropy = measure_texts(texts)
    trust = trust_vector(screened, entropy)
    return {
        "entropy": entropy,
        "trust_vector": trust,
        "decision": decide(trust, entropy, policy),
    }


def assess(validated, screened: dict, policy: AlethiaPolicy | None = None) -> dict:
    """Assess a validated request with its already-computed screen result.

    Returns the versioned assessment dict for the gateway result and
    the evidence stores.
    """
    texts = collect_texts(validated)
    entropy = measure_texts(texts)
    trust = trust_vector(screened, entropy)
    return {
        "schema_version": SCHEMA_VERSION,
        "input_schema_version": INPUT_SCHEMA_VERSION,
        "request_id": validated.request_id,
        "task_id": validated.task_id,
        "agent_id": validated.agent_id,
        "operation": validated.operation,
        "entropy": entropy,
        "trust_vector": trust,
        "decision": decide(trust, entropy, policy),
    }
