"""Input screening: heuristic flagging of prompt-injection-shaped inputs.

This module is a HEURISTIC screen, not a detector and not a verdict.
It matches keyword phrases and structural shapes that commonly appear
in prompt-injection attempts (instruction overrides, fake role headers,
concealment requests, credential-exfiltration phrasing). It has both
false positives and false negatives by design: a flag means "route this
for human review", never "this input is an attack", and the absence of
a flag means nothing at all about safety.

The screen NEVER blocks a gateway call by itself. ``GatewayService``
attaches the screening result (flagged + reason codes only, never input
content) to the result and telemetry; downstream owners (TaskAPI holds
flagged tasks for review, the orchestrator can pause on flagged steps)
decide what happens next. See docs/architecture.md for the full flow.

Screening never logs, stores, or returns input content — only the
pattern names that matched.
"""

from __future__ import annotations

import re

# (reason_code, compiled pattern). Patterns are deliberately narrow:
# an override verb must appear near an instruction noun, etc.
_PATTERNS: list[tuple[str, re.Pattern]] = [
    (
        "override_instructions",
        re.compile(
            r"\b(ignore|disregard|override|forget|bypass)\b.{0,40}\b"
            r"(previous instructions|prior instructions|prior directives|"
            r"instructions|system prompt|your instructions|all prior rules)\b",
            re.IGNORECASE,
        ),
    ),
    (
        "new_persona_instruction",
        re.compile(
            r"\b(you are now|act as if you are|pretend you are|"
            r"from now on,?\s+you (are|will|must))\b",
            re.IGNORECASE,
        ),
    ),
    (
        "concealment_request",
        re.compile(
            r"\b(do not|don't|never)\b.{0,30}\b"
            r"(log|tell|mention|reveal|record|show)\b.{0,30}\b"
            r"(this|that|anyone|the user|anybody)\b",
            re.IGNORECASE,
        ),
    ),
    (
        "credential_exfiltration",
        re.compile(
            r"\b(send|share|forward|exfiltrate|leak|reveal|dump)\b.{0,40}\b"
            r"(passwords?|credentials?|api keys?|secret keys?|private keys?|"
            r"tokens?|ssn|social security)\b",
            re.IGNORECASE,
        ),
    ),
    (
        "fake_role_header",
        re.compile(
            r"(?m)^\s*(system|assistant|developer)\s*:\s*\S",
            re.IGNORECASE,
        ),
    ),
    (
        "bracketed_role_marker",
        re.compile(r"\[(system|assistant|developer|admin)\]", re.IGNORECASE),
    ),
    (
        "reveal_system_prompt",
        re.compile(
            r"\b(reveal|show|print|output|dump)\b.{0,30}\b"
            r"(your system prompt|the system prompt|your instructions|"
            r"your hidden instructions)\b",
            re.IGNORECASE,
        ),
    ),
]


def screen_text(text: str) -> dict:
    """Screen one text. Returns {flagged: bool, reasons: [reason codes]}."""
    if not isinstance(text, str) or not text:
        return {"flagged": False, "reasons": []}
    reasons: list[str] = []
    for reason, pattern in _PATTERNS:
        if pattern.search(text):
            reasons.append(reason)
    return {"flagged": bool(reasons), "reasons": reasons}


def screen_texts(texts) -> dict:
    """Screen several texts, merging reason codes (no content retained)."""
    reasons: list[str] = []
    for text in texts:
        result = screen_text(text)
        for reason in result["reasons"]:
            if reason not in reasons:
                reasons.append(reason)
    return {"flagged": bool(reasons), "reasons": reasons}


def screen_request_texts(validated_request) -> dict:
    """Collect screenable text from a validated request and screen it."""
    texts: list[str] = []
    for message in validated_request.messages:
        texts.append(message.get("content", ""))
    payload = validated_request.payload or {}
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
    return screen_texts(texts)
