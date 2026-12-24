"""Labeled-sample demo with real measured numbers.

Builds a throwaway store in a temp dir from SAMPLE signals whose timestamps
are relative to now (so freshness math is exercised honestly), then runs
snapshot -> pack -> suggest. Nothing here is Erik's real context.
"""
from __future__ import annotations

import tempfile
from datetime import datetime, timedelta, timezone
from pathlib import Path

from .ranking import context_pack
from .signals import Store, iso, snapshot
from .suggest import suggestions


def run_demo(now: datetime | None = None) -> dict:
    now = now or datetime.now(timezone.utc)
    with tempfile.TemporaryDirectory() as td:
        store = Store.load(Path(td) / "signals.json", create=True)
        store.data["timezone"] = "America/Chicago"
        for src in ("calendar", "location", "project", "notes", "device"):
            store.data["sources"][src] = True
        store.save()
        h = timedelta(hours=1)
        fake_secret = "sk-" + "sampledemo" * 3  # constructed; not a real key
        store.add_signal("location", "Sample: home office", "Working from home (sample).",
                         observed_at=iso(now - timedelta(minutes=10)),
                         meta={"label": "home office"})
        store.add_signal("location", "Sample: downtown cafe", "Second location (sample conflict).",
                         observed_at=iso(now - timedelta(minutes=5)),
                         meta={"label": "downtown cafe"})
        store.add_signal("project", "Sample Project Alpha",
                         "Active project is Sample Project Alpha; shipping the "
                         "context pack feature next.",
                         observed_at=iso(now - h))
        store.add_signal("calendar", "Sample: design review",
                         "Review the context pack ranking with the team.",
                         observed_at=iso(now - h), critical=True,
                         meta={"start": iso(now + timedelta(minutes=90)),
                               "end": iso(now + timedelta(minutes=150))})
        store.add_signal("calendar", "Sample: overlapping call",
                         "Overlaps the design review (sample conflict).",
                         observed_at=iso(now - h),
                         meta={"start": iso(now + timedelta(minutes=120)),
                               "end": iso(now + timedelta(minutes=180))})
        store.add_signal("device", "Sample phone", "Battery low (sample).",
                         observed_at=iso(now - 3 * h), critical=True,
                         meta={"battery_pct": 15})
        store.add_signal("note", "Sample note: ranking",
                         f"Context pack ranking notes. Scratch key {fake_secret} "
                         "must be redacted on ingest.",
                         observed_at=iso(now - 2 * h))

        snap = snapshot(store, now=now)
        pack = context_pack(store, "context pack ranking design review",
                            token_budget=160, now=now)
        sugg = suggestions(store, now=now)
        return {
            "label": "SAMPLE demo data (fictional, timestamps relative to now); "
                     "numbers below are measured from this run",
            "signals_total": snap["counts"]["total"],
            "fresh": snap["counts"]["fresh"], "stale": snap["counts"]["stale"],
            "critical_stale": snap["counts"]["critical_stale"],
            "conflicts": [c["type"] for c in snap["conflicts"]],
            "redactions_on_ingest": snap["redactions_on_ingest"],
            "pack": {"query": pack["query"], "budget": pack["token_budget"],
                     "tokens_used": pack["tokens_used"],
                     "baseline_tokens": pack["baseline_tokens"],
                     "tokens_saved": pack["tokens_saved"],
                     "savings_pct": pack["savings_pct"],
                     "packed_ids": pack["packed_ids"],
                     "stale_in_pack": pack["stale_in_pack"],
                     "gaps": pack["gaps"]},
            "suggestions": [{"rule": s["rule"], "priority": s["priority"],
                             "signal_id": s["signal_id"]}
                            for s in sugg["suggestions"]],
        }
