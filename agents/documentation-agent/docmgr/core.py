"""Documentation core: docs inventory, freshness/staleness by date +
linked version, changelog builder from supplied entries or git log text,
broken-link check on local files, coverage checklist. Pure functions
over plain dicts plus read-only local file scanning.

Invariants: missing updated date/version -> unavailable, never guessed;
link check is local-files only (http/mailto/anchor links are counted as
skipped, never fetched); changelog text comes only from supplied entries
or supplied git log text — nothing is invented.
"""
from __future__ import annotations

import json
import re
from datetime import date
from pathlib import Path

DOC_STATUSES = ("published", "draft", "deprecated")
ENTRY_TYPES = ("added", "changed", "fixed", "removed", "deprecated",
               "security")
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
LINK_RE = re.compile(r"!?\[[^\]]*\]\(([^)\s]+)(?:\s+\"[^\"]*\")?\)")
CONVENTIONAL = {"feat": "added", "fix": "fixed", "perf": "changed",
                "refactor": "changed", "docs": "changed",
                "chore": "changed", "security": "security",
                "revert": "removed", "deprecate": "deprecated"}


class DocsError(ValueError):
    pass


def empty_store() -> dict:
    return {"label": None, "current_version": None, "docs": [],
            "changelog_entries": [], "required_topics": []}


def load_store(path) -> dict:
    p = Path(path)
    if not p.exists():
        raise DocsError(f"store not found: {path} (create one with `add`, "
                        "or run `demo` for the synthetic sample)")
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
    except json.JSONDecodeError as e:
        raise DocsError(f"invalid JSON in {path}: {e}") from e
    if not isinstance(data, dict):
        raise DocsError("store must be a JSON object")
    store = empty_store()
    store.update({k: data.get(k, v) for k, v in store.items()})
    for key in ("docs", "changelog_entries", "required_topics"):
        if not isinstance(store[key], list):
            raise DocsError(f"{key} must be a list")
    return store


def save_store(path, store: dict) -> None:
    Path(path).write_text(json.dumps(store, indent=2) + "\n", encoding="utf-8")


def _next_id(items, prefix):
    nums = [int(m.group(1)) for it in items
            if (m := re.match(rf"^{prefix}-(\d+)$", str(it.get("id", ""))))]
    return f"{prefix}-{(max(nums) + 1) if nums else 1}"


def _require(value, name):
    if value is None or (isinstance(value, str) and not value.strip()):
        raise DocsError(f"{name} is required")
    return value


def _add(store, key, item):
    if any(i["id"] == item["id"] for i in store[key]):
        raise DocsError(f"duplicate id {item['id']}")
    store[key].append(item)
    return item


def add_doc(store, title, path=None, version=None, updated=None, owner=None,
            category=None, topics=None, status="published", item_id=None):
    _require(title, "title")
    if status not in DOC_STATUSES:
        raise DocsError(f"status must be one of {DOC_STATUSES}")
    if updated is not None:
        if not DATE_RE.match(str(updated)):
            raise DocsError("updated must look like YYYY-MM-DD")
        try:
            date.fromisoformat(updated)
        except ValueError:
            raise DocsError(f"updated is not a real date: {updated!r}")
    return _add(store, "docs",
                {"id": item_id or _next_id(store["docs"], "DOC"),
                 "title": title, "path": path, "version": version,
                 "updated": updated, "owner": owner, "category": category,
                 "topics": list(topics or []), "status": status})


def freshness(store, as_of=None, stale_after_days=90) -> dict:
    """Age + linked-version staleness per doc. as_of defaults to today;
    pass it explicitly for reproducible reports."""
    as_of = as_of or date.today().isoformat()
    if not DATE_RE.match(str(as_of)):
        raise DocsError("as_of must look like YYYY-MM-DD")
    ref = date.fromisoformat(as_of)
    current = store.get("current_version")
    rows = []
    for d in store["docs"]:
        row = dict(d)
        flags = []
        if d.get("updated"):
            age = (ref - date.fromisoformat(d["updated"])).days
            row["age_days"] = age
            if age > int(stale_after_days):
                flags.append(f"stale: {age}d old (> {stale_after_days}d)")
            if age < 0:
                flags.append("updated date is in the future — check it")
        else:
            row["age_days"] = None
            flags.append("updated date missing — freshness unavailable")
        if current and d.get("version"):
            row["version_current"] = d["version"] == current
            if d["version"] != current:
                flags.append(f"linked version {d['version']} != current "
                             f"{current}")
        else:
            row["version_current"] = None
            flags.append("version link unavailable (doc version and/or "
                         "current_version missing)")
        row["flags"] = flags
        row["stale"] = any(f.startswith(("stale", "linked")) for f in flags)
        row["available"] = row["age_days"] is not None
        rows.append(row)
    return {"as_of": as_of, "stale_after_days": int(stale_after_days),
            "current_version": current, "docs": rows,
            "stale_docs": [r["id"] for r in rows if r["stale"]],
            "unknown_freshness": [r["id"] for r in rows
                                  if not r["available"]]}


def add_changelog_entry(store, version, text, entry_type="changed",
                        entry_date=None, item_id=None):
    _require(version, "version"); _require(text, "text")
    if entry_type not in ENTRY_TYPES:
        raise DocsError(f"type must be one of {ENTRY_TYPES}")
    if entry_date is not None and not DATE_RE.match(str(entry_date)):
        raise DocsError("date must look like YYYY-MM-DD")
    return _add(store, "changelog_entries",
                {"id": item_id or _next_id(store["changelog_entries"], "ENT"),
                 "version": version, "type": entry_type, "text": text,
                 "date": entry_date})


def parse_git_log(text: str) -> list:
    """Parse supplied `git log --oneline` text. Conventional-commit
    prefixes map to entry types; anything else is 'changed' and labeled
    unclassified. Merge commits are skipped and counted by caller via
    the 'skipped_merge' marker entries being absent."""
    entries = []
    for line in str(text).splitlines():
        line = line.strip()
        if not line:
            continue
        m = re.match(r"^([0-9a-f]{7,40})\s+(.*)$", line)
        subject = m.group(2) if m else line
        commit = m.group(1) if m else None
        if subject.lower().startswith("merge "):
            continue
        cm = re.match(r"^(\w+)(?:\([^)]*\))?!?:\s*(.*)$", subject)
        if cm and cm.group(1).lower() in CONVENTIONAL:
            entries.append({"type": CONVENTIONAL[cm.group(1).lower()],
                            "text": cm.group(2), "commit": commit,
                            "classified": True})
        else:
            entries.append({"type": "changed", "text": subject,
                            "commit": commit, "classified": False})
    return entries


def build_changelog(entries, version=None, entry_date=None) -> dict:
    """Markdown changelog grouped by type, from supplied entries only."""
    groups = {t: [] for t in ENTRY_TYPES}
    for e in entries:
        groups.get(e.get("type", "changed"), groups["changed"]).append(e)
    groups = {k: v for k, v in groups.items() if v}
    headings = {"added": "Added", "changed": "Changed", "fixed": "Fixed",
                "removed": "Removed", "deprecated": "Deprecated",
                "security": "Security"}
    lines = [f"# Changelog{(' ' + version) if version else ''}"
             f"{(' — ' + entry_date) if entry_date else ''}", ""]
    if not entries:
        lines.append("No changelog entries supplied — nothing to announce "
                     "(unavailable, not invented).")
    for t in ENTRY_TYPES:
        if t in groups:
            lines += [f"## {headings[t]}", ""]
            for e in groups[t]:
                suffix = f" ({e['commit']})" if e.get("commit") else ""
                if e.get("classified") is False:
                    suffix += " [unclassified]"
                lines.append(f"- {e['text']}{suffix}")
            lines.append("")
    return {"version": version, "date": entry_date,
            "entries": len(entries),
            "unclassified": sum(1 for e in entries
                                if e.get("classified") is False),
            "groups": {k: len(v) for k, v in groups.items()},
            "markdown": "\n".join(lines).rstrip() + "\n"}


def changelog_from_store(store, version=None) -> dict:
    entries = [e for e in store["changelog_entries"]
               if version is None or e.get("version") == version]
    dates = [e["date"] for e in entries if e.get("date")]
    return build_changelog(entries, version=version,
                           entry_date=max(dates) if dates else None)


def check_local_links(root) -> dict:
    """Broken relative-link check over local .md files. External URLs,
    mailto: and pure anchors are skipped (counted), never fetched."""
    root = Path(root)
    if not root.exists():
        raise DocsError(f"path not found: {root}")
    files = [root] if root.is_file() else sorted(root.rglob("*.md"))
    broken, checked, skipped = [], 0, 0
    for f in files:
        text = f.read_text(encoding="utf-8", errors="replace")
        for target in LINK_RE.findall(text):
            if re.match(r"^(https?|mailto|tel):", target) or \
                    target.startswith("#"):
                skipped += 1
                continue
            checked += 1
            rel = target.split("#", 1)[0]
            if rel and not (f.parent / rel).exists():
                broken.append({"file": str(f), "target": target})
    return {"root": str(root), "files_scanned": len(files),
            "local_links_checked": checked, "skipped_external_or_anchor":
            skipped, "broken": broken, "broken_count": len(broken),
            "note": "local files only; external links were not fetched"}


def add_required_topic(store, topic):
    _require(topic, "topic")
    if topic not in store["required_topics"]:
        store["required_topics"].append(topic)
    return {"topic": topic, "required_topics": store["required_topics"]}


def coverage(store) -> dict:
    """Which required topics have at least one published doc tagged."""
    required = store["required_topics"]
    covered, missing = {}, []
    for topic in required:
        docs = [d["id"] for d in store["docs"]
                if topic in (d.get("topics") or [])
                and d.get("status") == "published"]
        if docs:
            covered[topic] = docs
        else:
            missing.append(topic)
    return {"required_topics": required, "covered": covered,
            "missing": missing,
            "coverage_pct": (round(len(covered) / len(required) * 100, 2)
                             if required else None),
            "available": bool(required),
            "reason": None if required else
            "no required topics recorded — coverage unavailable"}
