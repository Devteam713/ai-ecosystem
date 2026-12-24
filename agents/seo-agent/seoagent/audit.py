
"""Page audit checklist over supplied HTML files (snapshots). No crawling,
no fetching: if a file was not supplied, it is not audited."""
from __future__ import annotations
import re
from html.parser import HTMLParser
from pathlib import Path
from .ingest import IngestError

class _Page(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.title = None; self._in_title = False; self._title_parts = []
        self.meta = {}; self.headings = []; self._heading = None; self._h_parts = []
        self.images = []; self.links = []; self.canonical = None
        self.lang = None; self.text_parts = []; self._skip = 0
    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "html": self.lang = a.get("lang")
        elif tag == "title": self._in_title = True
        elif tag == "meta":
            key = (a.get("name") or a.get("property") or "").lower()
            if key: self.meta[key] = a.get("content", "")
        elif tag == "link" and (a.get("rel") or "").lower() == "canonical":
            self.canonical = a.get("href")
        elif tag in ("h1", "h2", "h3", "h4", "h5", "h6"):
            self._heading = tag; self._h_parts = []
        elif tag == "img":
            self.images.append({"src": a.get("src"), "alt": a.get("alt")})
        elif tag == "a" and a.get("href"):
            self.links.append({"href": a["href"], "anchor": ""})
            self._link = self.links[-1]
        elif tag in ("script", "style"): self._skip += 1
    def handle_endtag(self, tag):
        if tag == "title":
            self._in_title = False
            self.title = "".join(self._title_parts).strip() or None
        elif tag == self._heading:
            self.headings.append({"level": int(tag[1]),
                                  "text": "".join(self._h_parts).strip()})
            self._heading = None
        elif tag in ("script", "style") and self._skip: self._skip -= 1
    def handle_data(self, data):
        if self._in_title: self._title_parts.append(data)
        if self._heading: self._h_parts.append(data)
        if not self._skip and data.strip():
            self.text_parts.append(data.strip())
            if getattr(self, "_link", None) is not None:
                self._link["anchor"] = (self._link["anchor"] + " " + data.strip()).strip()

def parse_html(text):
    p = _Page(); p.feed(text); return p

def _check(name, ok, detail):
    return {"check": name, "status": "pass" if ok else "fail", "detail": detail}

def audit_html(text, source="supplied-html"):
    p = parse_html(text)
    desc = p.meta.get("description") or None
    h1s = [h for h in p.headings if h["level"] == 1]
    skips = []
    prev = 0
    for h in p.headings:
        if prev and h["level"] > prev + 1:
            skips.append(f"h{prev} -> h{h['level']}: {h['text'][:40]!r}")
        prev = h["level"]
    no_alt = [i for i in p.images if not (i["alt"] or "").strip()]
    words = len(re.findall(r"\S+", " ".join(p.text_parts)))
    checks = [
        _check("title_present", bool(p.title), p.title or "no <title> in supplied HTML"),
        _check("title_length_30_60", bool(p.title) and 30 <= len(p.title) <= 60,
               f"{len(p.title) if p.title else 0} chars (guideline 30-60)"),
        _check("meta_description_present", bool(desc),
               desc or "no meta description in supplied HTML"),
        _check("meta_description_length_70_160", bool(desc) and 70 <= len(desc) <= 160,
               f"{len(desc) if desc else 0} chars (guideline 70-160)"),
        _check("single_h1", len(h1s) == 1, f"{len(h1s)} h1 element(s)"),
        _check("heading_hierarchy_no_skips", not skips,
               "; ".join(skips) or "no level skips"),
        _check("images_have_alt", not no_alt,
               f"{len(no_alt)}/{len(p.images)} images missing alt text"),
        _check("canonical_present", bool(p.canonical),
               p.canonical or "no canonical link in supplied HTML"),
        _check("html_lang_present", bool(p.lang), p.lang or "no lang attribute"),
        _check("viewport_meta_present", "viewport" in p.meta,
               p.meta.get("viewport") or "no viewport meta"),
        _check("word_count_at_least_300", words >= 300,
               f"{words} words of visible text (guideline, not a ranking rule)"),
    ]
    passed = sum(1 for c in checks if c["status"] == "pass")
    return {"source": source, "basis": "supplied HTML snapshot only; "
            "not a live crawl", "title": p.title, "meta_description": desc,
            "canonical": p.canonical, "lang": p.lang,
            "headings": p.headings, "word_count": words,
            "images": len(p.images), "images_missing_alt": len(no_alt),
            "links": len(p.links), "checks": checks,
            "score": {"passed": passed, "total": len(checks)}}

def audit_files(paths):
    results = []
    for path in paths:
        p = Path(path)
        if not p.is_file():
            raise IngestError(f"file not found: {path}")
        results.append(audit_html(p.read_text(encoding="utf-8", errors="replace"),
                                  source=str(path)))
    return {"pages": results,
            "note": "Audited supplied files only. No live crawling, fetching, "
                    "indexation or ranking claims."}
