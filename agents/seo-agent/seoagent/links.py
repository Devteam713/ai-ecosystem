
"""Internal link inventory from supplied HTML files."""
from __future__ import annotations
from pathlib import Path
from urllib.parse import urlparse
from .audit import parse_html
from .ingest import IngestError

def _is_internal(href, domain):
    if href.startswith(("#", "mailto:", "tel:", "javascript:")):
        return None  # not a page link
    parsed = urlparse(href)
    if not parsed.netloc:
        return True  # relative link
    if domain:
        return parsed.netloc.lower().removeprefix("www.") == \
            domain.lower().removeprefix("www.")
    return False  # absolute, no domain supplied: cannot call it internal

def link_inventory(paths, domain=None):
    pages, inbound = {}, {}
    for path in paths:
        p = Path(path)
        if not p.is_file():
            raise IngestError(f"file not found: {path}")
        page = parse_html(p.read_text(encoding="utf-8", errors="replace"))
        internal, external, other = [], [], 0
        for link in page.links:
            kind = _is_internal(link["href"], domain)
            if kind is None: other += 1
            elif kind:
                internal.append(link)
                target = urlparse(link["href"]).path or link["href"]
                inbound[target] = inbound.get(target, 0) + 1
            else: external.append(link)
        pages[str(path)] = {"internal_links": internal,
                            "external_links": external,
                            "non_page_links": other}
    # Orphans can only be judged within the supplied set: a supplied page
    # whose filename/path receives no internal link from the other files.
    supplied_names = {Path(p).name for p in paths}
    linked_names = {Path(t).name for t in inbound}
    return {"domain": domain, "pages": pages,
            "inbound_counts": dict(sorted(inbound.items())),
            "supplied_pages_with_no_inbound_in_set":
                sorted(supplied_names - linked_names),
            "note": "Inventory of supplied HTML only; orphan judgement is "
                    "limited to the supplied set, not the live site. "
                    "Absolute links count as internal only with --domain."}
