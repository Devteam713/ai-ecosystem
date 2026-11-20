"""Alethia semantic-survivability integration (SX-02).

This package connects trust vectors, linguistic entropy measurements, and
policy decisions to the Core gateway pipeline. It is a HEURISTIC layer,
not a detector and not a verdict about meaning: every signal here is a
shape statistic over input text (character/token entropy, repetition,
wordlikeness) plus the existing heuristic screen's reason codes. It can
flag or block by policy, but it cannot prove an input is malicious or
benign, and it never inspects anything but the request's own text.

Nothing in this package stores, logs, or returns input content. Outputs
are aggregate numbers, band labels, and reason codes only.

Import submodules directly (``core.alethia.assess``,
``core.alethia.entropy``, ``core.alethia.trust``,
``core.alethia.decision``); this ``__init__`` intentionally imports
nothing, so the gateway service can import ``core.alethia.assess``
without a circular import through the gateway package.
"""
