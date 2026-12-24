"""Signal store, per-source opt-in, freshness snapshot and conflicts.

A *signal* is one situational fact Erik supplied (file/JSON ingest or CLI):
time, a calendar event, a location label, the active project, a note, a
message excerpt, or device state. Nothing is fetched from a live service;
live calendar/device feeds are a gate Erik connects himself (see README).
"""
from __future__ import annotations

import hashlib
import json
import os
import tempfile
from datetime import datetime, timezone
from pathlib import Path

from .redact import redact, redact_obj

SOURCES = ("time", "calendar", "location", "project", "notes", "messages", "device")
KINDS = ("time", "calendar", "location", "project", "note", "message", "device", "deadline")
KIND_SOURCE = {"time": "time", "calendar": "calendar", "deadline": "calendar",
               "location": "location", "project": "project", "note": "notes",
               "message": "messages", "device": "device"}
DEFAULT_TTL = {"time": 60, "location": 3600, "device": 1800, "calendar": 86400,
               "deadline": 86400, "project": 86400, "message": 86400, "note": 604800}
# Privacy default: only the clock is on. Everything else is explicit opt-in.
DEFAULT_SOURCES = {s: s == "time" for s in SOURCES}
SCHEMA_VERSION = 1


class ContextError(ValueError):
    pass


def parse_time(value) -> datetime:
    if isinstance(value, datetime):
        dt = value
    elif isinstance(value, (int, float)):
        dt = datetime.fromtimestamp(value, tz=timezone.utc)
    elif isinstance(value, str) and value.strip():
        text = value.strip().replace("Z", "+00:00")
        try:
            dt = datetime.fromisoformat(text)
        except ValueError as e:
            raise ContextError(f"invalid timestamp: {value!r}") from e
    else:
        raise ContextError(f"invalid timestamp: {value!r}")
    return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)


def iso(dt: datetime) -> str:
    return dt.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")


class Store:
    def __init__(self, path, data=None):
        self.path = Path(path)
        self.data = data or {"schema_version": SCHEMA_VERSION, "version": 0,
                             "timezone": "UTC", "sources": dict(DEFAULT_SOURCES),
                             "signals": []}

    @classmethod
    def load(cls, path, create=False) -> "Store":
        p = Path(path)
        if not p.exists():
            if create:
                store = cls(p)
                store.save()
                return store
            raise ContextError(f"store not found: {p} (run init first)")
        try:
            data = json.loads(p.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as e:
            raise ContextError(f"cannot read store {p}: {e}") from e
        if not isinstance(data, dict) or data.get("schema_version", 1) > SCHEMA_VERSION:
            raise ContextError(f"unsupported store schema in {p}")
        data.setdefault("sources", dict(DEFAULT_SOURCES))
        for s in SOURCES:
            data["sources"].setdefault(s, DEFAULT_SOURCES[s])
        data.setdefault("signals", [])
        data.setdefault("timezone", "UTC")
        data.setdefault("version", 0)
        return cls(p, data)

    def save(self):
        self.data["version"] = int(self.data.get("version", 0)) + 1
        self.path.parent.mkdir(parents=True, exist_ok=True)
        fd, tmp = tempfile.mkstemp(dir=self.path.parent, suffix=".tmp")
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as f:
                json.dump(self.data, f, indent=2, ensure_ascii=False)
                f.write("\n")
                f.flush()
                os.fsync(f.fileno())
            os.replace(tmp, self.path)
        except BaseException:
            try:
                os.unlink(tmp)
            except OSError:
                pass
            raise

    # -- sources (opt-in) -------------------------------------------------
    def set_source(self, source: str, enabled: bool):
        if source not in SOURCES:
            raise ContextError(f"unknown source {source!r}; choose from {', '.join(SOURCES)}")
        self.data["sources"][source] = bool(enabled)
        self.save()
        return dict(self.data["sources"])

    def enabled(self, source: str) -> bool:
        return bool(self.data["sources"].get(source, False))

    # -- ingest -----------------------------------------------------------
    def add_signal(self, kind, title, text="", source=None, observed_at=None,
                   ttl_seconds=None, critical=False, meta=None, save=True) -> dict:
        if kind not in KINDS:
            raise ContextError(f"unknown kind {kind!r}; choose from {', '.join(KINDS)}")
        source = source or KIND_SOURCE[kind]
        if source not in SOURCES:
            raise ContextError(f"unknown source {source!r}")
        if not self.enabled(source):
            raise ContextError(
                f"source {source!r} is not opted in; enable it first "
                f"(sources --enable {source})")
        if not str(title).strip():
            raise ContextError("signal title must be non-empty")
        observed = parse_time(observed_at) if observed_at else datetime.now(timezone.utc)
        clean_title, n1, _ = redact(str(title))
        clean_text, n2, _ = redact(str(text or ""))
        clean_meta, n3 = redact_obj(meta or {})
        ttl = int(ttl_seconds) if ttl_seconds else DEFAULT_TTL[kind]
        if ttl <= 0:
            raise ContextError("ttl_seconds must be positive")
        digest = hashlib.sha256(
            f"{kind}|{clean_title}|{iso(observed)}|{len(self.data['signals'])}"
            .encode()).hexdigest()[:8]
        sig = {"id": f"{kind}-{digest}", "kind": kind, "source": source,
               "title": clean_title, "text": clean_text,
               "observed_at": iso(observed), "ttl_seconds": ttl,
               "critical": bool(critical), "meta": clean_meta,
               "redactions": n1 + n2 + n3}
        self.data["signals"].append(sig)
        if save:
            self.save()
        return sig

    def ingest_file(self, path, kind=None, source=None) -> dict:
        """Ingest a JSON signal/calendar file or a notes/messages text file.

        Disabled sources are skipped and reported, never silently stored.
        """
        p = Path(path)
        if not p.exists():
            raise ContextError(f"ingest file not found: {p}")
        added, skipped = [], []
        if p.suffix.lower() == ".json":
            try:
                raw = json.loads(p.read_text(encoding="utf-8"))
            except json.JSONDecodeError as e:
                raise ContextError(f"invalid JSON in {p}: {e}") from e
            items = _json_items(raw)
        else:
            k = kind or "note"
            items = [{"kind": k, "source": source, "title": p.name,
                      "text": p.read_text(encoding="utf-8", errors="replace"),
                      "observed_at": iso(datetime.fromtimestamp(
                          p.stat().st_mtime, tz=timezone.utc))}]
        for item in items:
            k = item.get("kind") or kind or "note"
            src = item.get("source") or source or KIND_SOURCE.get(k)
            if src and not self.enabled(src):
                skipped.append({"title": item.get("title", ""), "source": src,
                                "reason": "source_not_opted_in"})
                continue
            added.append(self.add_signal(
                k, item.get("title", ""), item.get("text", ""), source=src,
                observed_at=item.get("observed_at") or item.get("start"),
                ttl_seconds=item.get("ttl_seconds"),
                critical=item.get("critical", False),
                meta=item.get("meta") or _event_meta(item), save=False))
        if added:
            self.save()
        return {"added": [s["id"] for s in added], "skipped": skipped,
                "redactions": sum(s["redactions"] for s in added)}


def _event_meta(item):
    meta = {k: item[k] for k in ("start", "end", "due_at", "location",
                                 "battery_pct", "timezone", "label")
            if k in item}
    return meta


def _json_items(raw) -> list[dict]:
    if isinstance(raw, list):
        return raw
    if isinstance(raw, dict):
        if isinstance(raw.get("signals"), list):
            return raw["signals"]
        if isinstance(raw.get("events"), list):  # calendar export shape
            return [{"kind": "calendar", "title": e.get("title") or e.get("summary", ""),
                     "text": e.get("text") or e.get("description", ""),
                     "observed_at": e.get("observed_at"),
                     "critical": e.get("critical", False), "meta": _event_meta(e)}
                    for e in raw["events"]]
        return [raw]
    raise ContextError("JSON ingest must be an object or a list of signals")


def time_signal(store: Store, now: datetime) -> dict:
    tz_name = store.data.get("timezone", "UTC")
    try:
        from zoneinfo import ZoneInfo
        local = now.astimezone(ZoneInfo(tz_name))
    except Exception:
        tz_name, local = "UTC", now.astimezone(timezone.utc)
    return {"id": "time-now", "kind": "time", "source": "time",
            "title": f"Current time {local.strftime('%Y-%m-%d %H:%M %Z')}",
            "text": f"Timezone {tz_name}; UTC {iso(now)}",
            "observed_at": iso(now), "ttl_seconds": DEFAULT_TTL["time"],
            "critical": False, "meta": {"timezone": tz_name}, "redactions": 0}


def visible_signals(store: Store, now: datetime) -> list[dict]:
    sigs = [s for s in store.data["signals"] if store.enabled(s["source"])]
    if store.enabled("time"):
        sigs = [time_signal(store, now)] + sigs
    return sigs


def enrich(sig: dict, now: datetime) -> dict:
    observed = parse_time(sig["observed_at"])
    age = (now - observed).total_seconds()
    ttl = int(sig.get("ttl_seconds") or DEFAULT_TTL.get(sig["kind"], 86400))
    return {**sig, "age_seconds": round(age, 1), "ttl_seconds": ttl,
            "stale": age > ttl, "future": age < -60}


def find_conflicts(enriched: list[dict]) -> list[dict]:
    conflicts = []
    for kind, ctype in (("location", "location_conflict"),
                        ("project", "project_conflict")):
        fresh = [s for s in enriched if s["kind"] == kind and not s["stale"]]
        labels = {(s.get("meta", {}).get("label") or s["title"]).strip().lower()
                  for s in fresh}
        if len(labels) > 1:
            conflicts.append({"type": ctype,
                              "signal_ids": [s["id"] for s in fresh],
                              "detail": f"{len(labels)} fresh {kind} signals disagree: "
                                        + ", ".join(sorted(labels))})
    events = []
    for s in enriched:
        meta = s.get("meta", {})
        if s["kind"] in ("calendar", "deadline") and meta.get("start") and meta.get("end"):
            try:
                events.append((parse_time(meta["start"]), parse_time(meta["end"]), s))
            except ContextError:
                conflicts.append({"type": "unparseable_event_time",
                                  "signal_ids": [s["id"]],
                                  "detail": f"event {s['title']!r} has unparseable start/end"})
    events.sort(key=lambda e: e[0])
    for (s1, e1, a), (s2, e2, b) in zip(events, events[1:]):
        if s2 < e1:
            conflicts.append({"type": "calendar_overlap",
                              "signal_ids": [a["id"], b["id"]],
                              "detail": f"{a['title']!r} overlaps {b['title']!r}"})
    for s in enriched:
        if s["future"]:
            conflicts.append({"type": "future_signal", "signal_ids": [s["id"]],
                              "detail": f"{s['title']!r} observed_at is in the future "
                                        f"(age {s['age_seconds']}s); clock skew?"})
    return conflicts


def snapshot(store: Store, now: datetime | None = None) -> dict:
    now = now or datetime.now(timezone.utc)
    enriched = [enrich(s, now) for s in visible_signals(store, now)]
    conflicts = find_conflicts(enriched)
    return {
        "generated_at": iso(now),
        "timezone": store.data.get("timezone", "UTC"),
        "sources": dict(store.data["sources"]),
        "signals": enriched,
        "counts": {"total": len(enriched),
                   "fresh": sum(1 for s in enriched if not s["stale"]),
                   "stale": sum(1 for s in enriched if s["stale"]),
                   "critical_stale": sum(1 for s in enriched
                                         if s["stale"] and s.get("critical"))},
        "conflicts": conflicts,
        "redactions_on_ingest": sum(s.get("redactions", 0) for s in enriched),
        "note": "Stale signals are labeled stale; never treat them as current.",
    }
