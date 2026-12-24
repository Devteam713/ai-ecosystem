"""Source loading: local files offline-first; URLs fetched ONLY on
explicit opt-in (fetch_urls=True / CLI --fetch-urls).

A source that cannot be read is reported unavailable with a reason --
never replaced with invented content. Citations can only point at
sources actually loaded here; there is no other citation source.
"""
from __future__ import annotations

import html
import json
import re
import urllib.error
import urllib.request
from dataclasses import dataclass, field
from pathlib import Path

MAX_FETCH_BYTES = 2_000_000
FETCH_TIMEOUT_S = 15
_META_KEYS = ("title", "author", "date", "publisher", "source", "url",
              "type", "peer_reviewed", "primary")


class SourceError(ValueError):
    """Clean, user-facing input error (CLI exit 2)."""


@dataclass
class Source:
    source_id: str                 # S1, S2, ... assigned in supply order
    origin: str                    # file path or URL, as supplied
    kind: str                      # "local_file" | "url"
    available: bool
    reason: str = ""               # why unavailable, when it is
    text: str = ""
    metadata: dict = field(default_factory=dict)
    synthetic: bool = False

    @property
    def word_count(self) -> int:
        return len(self.text.split())

    def coverage(self) -> dict:
        return {
            "source_id": self.source_id,
            "origin": self.origin,
            "kind": self.kind,
            "available": self.available,
            "reason": self.reason or None,
            "synthetic_sample": self.synthetic,
            "words": self.word_count if self.available else None,
            "title": self.metadata.get("title"),
            "author": self.metadata.get("author"),
            "date": self.metadata.get("date"),
            "publisher": self.metadata.get("publisher")
                         or self.metadata.get("source"),
            "type": self.metadata.get("type"),
            "url": self.metadata.get("url"),
        }


def _parse_metadata(text: str) -> tuple[dict, str]:
    """Parse a simple `Key: value` header (optionally --- fenced) from
    the first 25 lines. Returns (metadata, body_without_header_lines).
    Missing keys stay missing -- they score 0 / unavailable later."""
    lines = text.splitlines()
    meta: dict[str, str] = {}
    consumed: set[int] = set()
    in_fence = bool(lines and lines[0].strip() == "---")
    for i, line in enumerate(lines[:25]):
        stripped = line.strip().lstrip("#").strip()
        if stripped == "---":
            consumed.add(i)
            if i > 0:
                break
            continue
        m = re.match(r"^([A-Za-z][A-Za-z _-]{1,30}):\s*(.+)$", stripped)
        if m:
            key = m.group(1).strip().lower().replace(" ", "_") \
                .replace("-", "_")
            if key in _META_KEYS and key not in meta:
                meta[key] = m.group(2).strip()
                consumed.add(i)
                continue
        if not in_fence and meta and stripped:
            break
    body = "\n".join(l for i, l in enumerate(lines) if i not in consumed)
    return meta, body


def _is_synthetic(text: str, origin: str) -> bool:
    head = "\n".join(text.splitlines()[:5]).lower()
    return "synthetic" in head or "synthetic" in Path(origin).name.lower()


def load_local_file(path: str | Path, source_id: str) -> Source:
    p = Path(path)
    if not p.is_file():
        return Source(source_id, str(path), "local_file", False,
                      f"file not found: {path}")
    try:
        raw = p.read_text(encoding="utf-8", errors="strict")
    except (OSError, UnicodeDecodeError) as e:
        return Source(source_id, str(path), "local_file", False,
                      f"could not read as UTF-8 text: {e}")
    if p.suffix.lower() == ".json":
        try:
            data = json.loads(raw)
        except json.JSONDecodeError as e:
            return Source(source_id, str(path), "local_file", False,
                          f"invalid JSON: {e}")
        if isinstance(data, dict):
            meta = {k: str(data[k]) for k in _META_KEYS
                    if data.get(k) not in (None, "")}
            body = str(data.get("text") or data.get("body") or "")
            if not body:
                return Source(source_id, str(path), "local_file", False,
                              "JSON source has no 'text'/'body' field")
            return Source(source_id, str(path), "local_file", True,
                          text=body, metadata=meta,
                          synthetic=_is_synthetic(raw, str(path)))
        return Source(source_id, str(path), "local_file", False,
                      "JSON source must be an object with a 'text' field")
    meta, body = _parse_metadata(raw)
    if not body.strip():
        return Source(source_id, str(path), "local_file", False,
                      "file contains no body text")
    return Source(source_id, str(path), "local_file", True, text=body,
                  metadata=meta, synthetic=_is_synthetic(raw, str(path)))


def read_url_list(path: str | Path) -> list[str]:
    """One URL per line; blank lines and #-comments ignored."""
    p = Path(path)
    if not p.is_file():
        raise SourceError(f"URL list file not found: {path}")
    urls = []
    for line in p.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line and not line.startswith("#"):
            urls.append(line)
    if not urls:
        raise SourceError(f"URL list {path} contains no URLs")
    return urls


def _html_to_text(raw: str) -> str:
    raw = re.sub(r"(?is)<(script|style|noscript).*?</\1>", " ", raw)
    raw = re.sub(r"(?s)<[^>]+>", " ", raw)
    return re.sub(r"\s+", " ", html.unescape(raw)).strip()


def load_url(url: str, source_id: str, fetch: bool) -> Source:
    """Without fetch=True the URL is listed but NOT contacted: it is
    unavailable, honestly, and contributes no claims or citations."""
    if not re.match(r"^https?://", url):
        return Source(source_id, url, "url", False,
                      "only http:// and https:// URLs are supported")
    if not fetch:
        return Source(source_id, url, "url", False,
                      "not fetched: URL fetching is opt-in "
                      "(pass --fetch-urls to fetch)")
    req = urllib.request.Request(
        url, headers={"User-Agent": "research-agent/1.0 (offline-first; "
                                    "explicit opt-in fetch)"})
    try:
        with urllib.request.urlopen(req, timeout=FETCH_TIMEOUT_S) as resp:
            raw = resp.read(MAX_FETCH_BYTES + 1)
            ctype = resp.headers.get_content_type()
    except (urllib.error.URLError, OSError, ValueError) as e:
        return Source(source_id, url, "url", False, f"fetch failed: {e}")
    if len(raw) > MAX_FETCH_BYTES:
        return Source(source_id, url, "url", False,
                      f"response exceeds {MAX_FETCH_BYTES} byte cap")
    text = raw.decode("utf-8", errors="replace")
    if "html" in ctype or "<html" in text[:500].lower():
        text = _html_to_text(text)
    if not text.strip():
        return Source(source_id, url, "url", False,
                      "fetched page contained no extractable text")
    meta, body = _parse_metadata(text)
    meta.setdefault("url", url)
    return Source(source_id, url, "url", True, text=body, metadata=meta,
                  synthetic=_is_synthetic(text, url))


def load_sources(paths=(), urls=(), fetch_urls: bool = False) -> list[Source]:
    """Load every supplied source, in order, ids S1..Sn. Unreadable /
    unfetched sources stay in the list as unavailable -- coverage first."""
    sources: list[Source] = []
    for path in paths:
        sources.append(load_local_file(path, f"S{len(sources) + 1}"))
    for url in urls:
        sources.append(load_url(url, f"S{len(sources) + 1}",
                                fetch=fetch_urls))
    if not sources:
        raise SourceError("no sources supplied: pass local files and/or "
                          "--urls <file>")
    return sources
