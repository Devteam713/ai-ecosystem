"""Universal registry: entities of any type (agents, assets, domains,
accounts, licenses, keys-by-reference, subscriptions, equipment, ...).

Entity: {id, type, name, owner, status, created, expires, tags,
reference, notes}. `reference` points at where a thing lives (vault path,
registrar account, workspace dir) -- secret VALUES are refused by
validation, never stored. Stdlib only; missing dates named, not invented.
"""
from __future__ import annotations
import csv, io, json, os, re, tempfile
from collections import Counter, defaultdict
from datetime import date, datetime, timezone
from pathlib import Path

KNOWN_TYPES = ["agent", "asset", "domain", "account", "license", "key",
               "subscription", "equipment"]
FIELDS = ["id", "type", "name", "owner", "status", "created", "expires",
          "tags", "reference", "notes"]
ALIASES = {"created_date": "created", "expires_date": "expires",
           "expiry": "expires", "expiry_date": "expires", "ref": "reference"}
FORBIDDEN_FIELDS = {"password", "passwd", "pwd", "secret", "api_key", "apikey",
                    "access_token", "auth_token", "token", "private_key",
                    "seed", "seed_phrase", "mnemonic", "credential",
                    "credentials", "client_secret", "session_key"}
SECRET_PATTERNS = [
    re.compile(r"\bsk-(?:live-|test-|proj-)?[A-Za-z0-9_-]{16,}"),
    re.compile(r"\b(?:sk|rk|pk)_live_[A-Za-z0-9]{16,}"),
    re.compile(r"\bgh[pousr]_[A-Za-z0-9]{20,}"),
    re.compile(r"\bgithub_pat_[A-Za-z0-9_]{20,}"),
    re.compile(r"\bAKIA[0-9A-Z]{16}\b"),
    re.compile(r"\bxox[baprs]-[A-Za-z0-9-]{10,}"),
    re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----"),
    re.compile(r"\bBearer\s+[A-Za-z0-9._-]{16,}", re.I),
    re.compile(r"\beyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{5,}"),
    re.compile(r"(?i)\b(?:password|passwd|api[_-]?key|secret|access[_-]?token|"
               r"private[_-]?key)\s*[:=]\s*\S+"),
    re.compile(r"\b[0-9a-fA-F]{40,}\b"),                 # long hex token
    re.compile(r"\b[A-Za-z0-9+/]{40,}={0,2}\b"),          # long base64-ish token
    re.compile(r"\b[A-Za-z0-9_-]{48,}\b"),                # very long opaque token
]

class SecretRefusedError(ValueError):
    """A secret value was offered where only a reference may be stored."""

def _check_secret(field, value):
    if isinstance(value, str):
        for pat in SECRET_PATTERNS:
            if pat.search(value):
                raise SecretRefusedError(
                    f"secret value refused in field '{field}': store a "
                    "reference only (e.g. a vault path like "
                    "vault://service/item), never the secret value itself")
    elif isinstance(value, (list, tuple)):
        for v in value:
            _check_secret(field, v)
    elif isinstance(value, dict):
        for k, v in value.items():
            _check_secret(str(k), v)

def normalize_name(name) -> str:
    return re.sub(r"[^a-z0-9]+", " ", str(name or "").lower()).strip()

def validate_entity(entity) -> dict:
    """Return a normalized entity dict; raise ValueError on bad input,
    SecretRefusedError on any secret-shaped value or forbidden field."""
    if not isinstance(entity, dict):
        raise ValueError("entity must be a JSON object")
    raw = {}
    for k, v in entity.items():
        key = ALIASES.get(str(k).strip().lower(), str(k).strip().lower())
        if key in FORBIDDEN_FIELDS and v not in (None, ""):
            raise SecretRefusedError(
                f"secret value refused: field '{k}' may not be stored; "
                "register a reference (e.g. vault path) in 'reference' instead")
        raw[key] = v
    unknown = sorted(set(raw) - set(FIELDS) - {"_label"})
    if unknown:
        raise ValueError(f"unknown entity field(s): {', '.join(unknown)} "
                         f"(allowed: {', '.join(FIELDS)})")
    for field in FIELDS:
        if field in raw:
            _check_secret(field, raw[field])
    etype = str(raw.get("type") or "").strip().lower()
    name = str(raw.get("name") or "").strip()
    if not etype:
        raise ValueError("entity 'type' is required (e.g. agent, domain, "
                         "license, key, subscription, equipment)")
    if not name:
        raise ValueError("entity 'name' is required")
    eid = str(raw.get("id") or "").strip() or \
        re.sub(r"[^a-z0-9]+", "-", f"{etype}-{name}".lower()).strip("-")
    tags = raw.get("tags") or []
    if isinstance(tags, str):
        tags = [t.strip() for t in re.split(r"[;,]", tags) if t.strip()]
    if not isinstance(tags, list) or not all(isinstance(t, str) for t in tags):
        raise ValueError("'tags' must be a list of strings")
    out = {"id": eid, "type": etype, "name": name,
           "owner": (str(raw["owner"]).strip() if raw.get("owner") else None),
           "status": str(raw.get("status") or "active").strip().lower(),
           "created": raw.get("created") or None,
           "expires": raw.get("expires") or None,
           "tags": sorted({t.strip().lower() for t in tags if t.strip()}),
           "reference": (str(raw["reference"]).strip()
                         if raw.get("reference") else None),
           "notes": (str(raw["notes"]).strip() if raw.get("notes") else None)}
    for f in ("created", "expires"):
        if out[f] is not None:
            try:
                out[f] = date.fromisoformat(str(out[f])[:10]).isoformat()
            except ValueError:
                raise ValueError(f"'{f}' must be an ISO date (YYYY-MM-DD), "
                                 f"got {out[f]!r}")
    return out

def validate_entities(entities) -> list:
    if not isinstance(entities, list):
        raise ValueError("entities must be a list")
    return [validate_entity(e) for e in entities]

def load_json(path):
    p = Path(path)
    if not p.exists():
        raise ValueError(f"file not found: {path}")
    return json.loads(p.read_text(encoding="utf-8"))

def entities_of(data) -> list:
    if isinstance(data, dict):
        return validate_entities(data.get("entities", []))
    return validate_entities(data)

def load_registry(path) -> dict:
    data = load_json(path)
    return {"_label": data.get("_label") if isinstance(data, dict) else None,
            "entities": entities_of(data),
            "audit": data.get("audit", []) if isinstance(data, dict) else []}

def registry_summary(entities) -> dict:
    ents = validate_entities(entities)
    return {"entity_count": len(ents),
            "by_type": dict(sorted(Counter(e["type"] for e in ents).items())),
            "by_status": dict(sorted(Counter(e["status"] for e in ents).items())),
            "by_owner": dict(sorted(Counter(e["owner"] or "(no owner)"
                                            for e in ents).items())),
            "known_types": KNOWN_TYPES,
            "entities": ents}

def search_entities(entities, type=None, status=None, owner=None,
                    tag=None, text=None) -> dict:
    ents = validate_entities(entities)
    def keep(e):
        if type and e["type"] != type.strip().lower():
            return False
        if status and e["status"] != status.strip().lower():
            return False
        if owner and (e["owner"] or "").lower() != owner.strip().lower():
            return False
        if tag and tag.strip().lower() not in e["tags"]:
            return False
        if text:
            hay = " ".join(str(e[f] or "") for f in
                           ("id", "type", "name", "owner", "status",
                            "reference", "notes")) + " " + " ".join(e["tags"])
            if text.strip().lower() not in hay.lower():
                return False
        return True
    hits = [e for e in ents if keep(e)]
    return {"filters": {"type": type, "status": status, "owner": owner,
                        "tag": tag, "text": text},
            "match_count": len(hits), "searched": len(ents),
            "matches": hits}

def expiry_alerts(entities, as_of=None, within_days=30) -> dict:
    ref = date.fromisoformat(as_of) if as_of else date.today()
    alerts, missing = [], []
    for e in validate_entities(entities):
        if not e["expires"]:
            missing.append({"id": e["id"], "type": e["type"], "name": e["name"]})
            continue
        days = (date.fromisoformat(e["expires"]) - ref).days
        alerts.append({"id": e["id"], "type": e["type"], "name": e["name"],
                       "owner": e["owner"], "status": e["status"],
                       "expires": e["expires"], "days_until": days,
                       "overdue": days < 0,
                       "within_window": days <= within_days})
    alerts.sort(key=lambda a: a["days_until"])
    due = [a for a in alerts if a["within_window"]]
    return {"as_of": ref.isoformat(), "within_days": within_days,
            "alerts": due, "alert_count": len(due),
            "overdue_count": sum(1 for a in due if a["overdue"]),
            "all_expiries_sorted": alerts,
            "missing_expiry": missing,
            "missing_expiry_count": len(missing),
            "note": "entities with no expires date are named in "
                    "missing_expiry, never assumed non-expiring"}

def find_duplicates(entities) -> dict:
    ents = validate_entities(entities)
    by_name, by_ref, by_id = defaultdict(list), defaultdict(list), defaultdict(list)
    for e in ents:
        by_name[(e["type"], normalize_name(e["name"]))].append(e["id"])
        if e["reference"]:
            by_ref[e["reference"].strip().lower()].append(e["id"])
        by_id[e["id"]].append(e["id"])
    name_groups = [{"type": t, "normalized_name": n, "ids": ids}
                   for (t, n), ids in sorted(by_name.items()) if len(ids) > 1]
    ref_groups = [{"reference": r, "ids": ids}
                  for r, ids in sorted(by_ref.items()) if len(ids) > 1]
    id_groups = [{"id": i, "count": len(ids)}
                 for i, ids in sorted(by_id.items()) if len(ids) > 1]
    return {"entity_count": len(ents),
            "duplicate_name_groups": name_groups,
            "duplicate_reference_groups": ref_groups,
            "duplicate_ids": id_groups,
            "has_duplicates": bool(name_groups or ref_groups or id_groups)}

def export_json(entities) -> str:
    return json.dumps({"entities": validate_entities(entities)}, indent=2) + "\n"

def import_json(text) -> list:
    return entities_of(json.loads(text))

def export_csv(entities) -> str:
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=FIELDS)
    w.writeheader()
    for e in validate_entities(entities):
        row = {f: ("" if e[f] is None else e[f]) for f in FIELDS}
        row["tags"] = ";".join(e["tags"])
        w.writerow(row)
    return buf.getvalue()

def import_csv(text) -> list:
    rows = list(csv.DictReader(io.StringIO(text)))
    ents = []
    for r in rows:
        e = {f: (r.get(f) or "").strip() or None for f in FIELDS}
        e["tags"] = [t for t in (r.get("tags") or "").split(";") if t.strip()]
        ents.append(e)
    return validate_entities(ents)

def fleet_sync(workspace, entities) -> dict:
    """Read-only scan: *-agent dirs in workspace vs registered agent
    entities (matched by normalized name, id, or reference basename)."""
    ws = Path(workspace).expanduser()
    if not ws.is_dir():
        raise ValueError(f"workspace dir not found: {workspace}")
    on_disk = sorted(p.name for p in ws.iterdir()
                     if p.is_dir() and p.name.endswith("-agent"))
    agents = [e for e in validate_entities(entities) if e["type"] == "agent"]
    registered_names = {}
    for e in agents:
        for cand in (e["name"], e["id"],
                     Path(e["reference"]).name if e["reference"] else None):
            if cand:
                registered_names.setdefault(
                    re.sub(r"[^a-z0-9]+", "-", cand.lower()).strip("-"), e["id"])
    disk_keys = {re.sub(r"[^a-z0-9]+", "-", d.lower()).strip("-"): d
                 for d in on_disk}
    registered = sorted(disk_keys[k] for k in disk_keys if k in registered_names)
    unregistered = sorted(disk_keys[k] for k in disk_keys
                          if k not in registered_names)
    # an agent entity may register several candidate keys; missing counts
    # entities none of whose keys are on disk
    missing_ids = []
    for e in agents:
        keys = [re.sub(r"[^a-z0-9]+", "-", c.lower()).strip("-")
                for c in (e["name"], e["id"],
                          Path(e["reference"]).name if e["reference"] else None)
                if c]
        if not any(k in disk_keys for k in keys):
            missing_ids.append(e["id"])
    return {"workspace": str(ws), "scan": "read-only",
            "on_disk_agent_dirs": on_disk, "on_disk_count": len(on_disk),
            "registered_agent_entities": [e["id"] for e in agents],
            "registered_agent_count": len(agents),
            "registered": registered, "registered_count": len(registered),
            "unregistered_on_disk": unregistered,
            "unregistered_count": len(unregistered),
            "missing_on_disk": sorted(missing_ids),
            "missing_count": len(missing_ids),
            "drift": bool(unregistered or missing_ids)}

class RegistryStore:
    """JSON file store with append-only audit log and atomic writes."""
    def __init__(self, path):
        self.path = Path(path)
        if self.path.exists():
            data = load_registry(self.path)
            self._label, self.entities, self.audit = \
                data["_label"], data["entities"], list(data["audit"])
        else:
            self._label, self.entities, self.audit = None, [], []

    def _save(self):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        payload = {}
        if self._label:
            payload["_label"] = self._label
        payload["entities"] = self.entities
        payload["audit"] = self.audit
        fd, tmp = tempfile.mkstemp(dir=str(self.path.parent),
                                   prefix=self.path.name + ".", suffix=".tmp")
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as f:
                f.write(json.dumps(payload, indent=2) + "\n")
                f.flush(); os.fsync(f.fileno())
            os.replace(tmp, self.path)  # atomic on same filesystem
        except BaseException:
            if os.path.exists(tmp):
                os.unlink(tmp)
            raise

    def _log(self, action, entity_id, changed, at=None, actor=None):
        entry = {"seq": len(self.audit) + 1, "action": action,
                 "entity_id": entity_id, "changed_fields": changed,
                 "actor": actor,
                 "at": at or datetime.now(timezone.utc).isoformat()}
        self.audit.append(entry)
        return entry

    def add(self, entity, at=None, actor=None) -> dict:
        e = validate_entity(entity)
        if any(x["id"] == e["id"] for x in self.entities):
            raise ValueError(f"entity id already registered: {e['id']}")
        self.entities.append(e)
        entry = self._log("add", e["id"], sorted(e), at, actor)
        self._save()
        return {"added": e, "audit_entry": entry,
                "entity_count": len(self.entities)}

    def update(self, entity_id, changes, at=None, actor=None) -> dict:
        if not isinstance(changes, dict) or not changes:
            raise ValueError("changes must be a non-empty JSON object")
        for i, cur in enumerate(self.entities):
            if cur["id"] == entity_id:
                merged = dict(cur); merged.update(changes)
                if str(merged.get("id")) != entity_id:
                    raise ValueError("entity id cannot be changed")
                new = validate_entity(merged)
                changed = sorted(f for f in FIELDS if new[f] != cur[f])
                self.entities[i] = new
                entry = self._log("update", entity_id, changed, at, actor)
                self._save()
                return {"updated": new, "changed_fields": changed,
                        "audit_entry": entry}
        raise ValueError(f"no entity with id: {entity_id}")

    def import_entities(self, entities, at=None, actor=None) -> dict:
        ents = validate_entities(entities)
        ids = [e["id"] for e in ents]
        if len(set(ids)) != len(ids):
            raise ValueError("import contains duplicate entity ids")
        self.entities = ents
        entry = self._log("import", None, ["entities"], at, actor)
        self._save()
        return {"imported_count": len(ents), "audit_entry": entry,
                "store": str(self.path)}
