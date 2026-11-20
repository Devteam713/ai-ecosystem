"""Bounded local outbox for Edge forwarding (SX-08).

Pending envelopes live in one JSONL file; each record is
``{"envelope": {...}, "attempts": n}``. The queue is BOUNDED: when
an enqueue would pass ``max_entries``, the oldest records are
dropped first and counted — the outbox never grows without limit,
no matter how long Core is unreachable. Counters
(enqueued/delivered/dropped/dead_lettered/auth_rejected) persist in
a sidecar JSON file so an operator can see loss, not just success.

Dead-lettering is the end of the line for one envelope: transient
failures move there after ``max_attempts`` attempts, and auth
rejections move there immediately (a bad key will not fix itself
by retrying). Dead letters are kept in a sibling file for operator
review, never silently discarded.
"""

from __future__ import annotations

import json
import os

from core.store.store import atomic_write_json, read_json, read_jsonl

_COUNTER_KEYS = ("enqueued", "delivered", "dropped", "dead_lettered", "auth_rejected")


class Outbox:
    """Bounded, file-backed queue of envelopes awaiting delivery."""

    def __init__(self, path: str, max_entries: int = 1000, max_attempts: int = 5) -> None:
        if max_entries < 1:
            raise ValueError("max_entries must be >= 1")
        if max_attempts < 1:
            raise ValueError("max_attempts must be >= 1")
        self.path = os.path.abspath(path)
        self.dead_path = self.path + ".dead"
        self.counters_path = self.path + ".counters.json"
        self.max_entries = max_entries
        self.max_attempts = max_attempts
        os.makedirs(os.path.dirname(self.path) or ".", exist_ok=True)
        self._counters: dict = {key: 0 for key in _COUNTER_KEYS}
        self._counters.update(
            {k: v for k, v in read_json(self.counters_path, {}).items() if k in _COUNTER_KEYS}
        )

    def _save_counters(self) -> None:
        atomic_write_json(self.counters_path, self._counters)

    def _write_records(self, records: list[dict]) -> None:
        tmp = self.path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as handle:
            for record in records:
                handle.write(json.dumps(record, sort_keys=True) + "\n")
        os.replace(tmp, self.path)

    def counters(self) -> dict:
        return dict(self._counters)

    def pending(self) -> list[dict]:
        """Pending records in enqueue order."""
        return read_jsonl(self.path)

    def pending_envelopes(self) -> list[dict]:
        return [record["envelope"] for record in self.pending()]

    def enqueue(self, envelope: dict) -> str:
        """Append an envelope, dropping oldest first if over capacity."""
        records = self.pending()
        records.append({"envelope": envelope, "attempts": 0})
        dropped = 0
        while len(records) > self.max_entries:
            records.pop(0)
            dropped += 1
        self._write_records(records)
        self._counters["enqueued"] += 1
        self._counters["dropped"] += dropped
        self._save_counters()
        return envelope["envelope_id"]

    def _rewrite_without(self, envelope_id: str) -> dict | None:
        records = self.pending()
        kept = []
        removed = None
        for record in records:
            if record["envelope"]["envelope_id"] == envelope_id and removed is None:
                removed = record
            else:
                kept.append(record)
        if removed is not None:
            self._write_records(kept)
        return removed

    def _dead_letter(self, record: dict, reason: str) -> None:
        with open(self.dead_path, "a", encoding="utf-8") as handle:
            handle.write(json.dumps({**record, "reason": reason}, sort_keys=True) + "\n")

    def mark_delivered(self, envelope_id: str) -> None:
        if self._rewrite_without(envelope_id) is not None:
            self._counters["delivered"] += 1
            self._save_counters()

    def mark_failed(self, envelope_id: str) -> str:
        """Record a transient failure. Returns 'kept' or 'dead_lettered'."""
        record = self._rewrite_without(envelope_id)
        if record is None:
            return "kept"
        record["attempts"] += 1
        if record["attempts"] >= self.max_attempts:
            self._dead_letter(record, "max_attempts")
            self._counters["dead_lettered"] += 1
            self._save_counters()
            return "dead_lettered"
        records = self.pending()
        records.append(record)
        self._write_records(records)
        self._save_counters()
        return "kept"

    def mark_auth_rejected(self, envelope_id: str) -> None:
        """Auth failures are permanent for this envelope: dead-letter, no retry."""
        record = self._rewrite_without(envelope_id)
        if record is not None:
            self._dead_letter(record, "auth_rejected")
            self._counters["auth_rejected"] += 1
            self._save_counters()

    def dead_letters(self) -> list[dict]:
        return read_jsonl(self.dead_path)
