"""Relevance scoring vs a supplied asset profile.

Profile (JSON file or CLI flags): {name, sector, stack: [...],
keywords: [...]}. Score, stated plainly: sector match 40 + stack
matches 20 each (cap 40) + keyword matches in tags/title/description
10 each (cap 20), total cap 100. No profile => relevance unavailable.
An indicator with no sector/stack/tags/title/description metadata is
unscorable (unavailable), not zero. This is keyword matching over
supplied metadata, not attribution or threat assessment.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

from .ingest import IngestError
from .register import public_row
from .safety import row_secret_category


def load_profile(path) -> dict:
    p = Path(path)
    if not p.is_file():
        raise IngestError(f"profile file not found: {path}")
    try:
        data = json.loads(p.read_text(encoding="utf-8-sig"))
    except json.JSONDecodeError as exc:
        raise IngestError(f"invalid JSON in profile {path}: {exc}") from exc
    if not isinstance(data, dict):
        raise IngestError("profile must be a JSON object")
    if row_secret_category(data):
        raise IngestError("profile contains a secret-shaped value; "
                          "refused, not echoed")
    return normalize_profile(data)


def normalize_profile(data: dict) -> dict:
    def lst(v):
        if isinstance(v, list):
            return [str(x).strip().lower() for x in v if str(x).strip()]
        if v:
            return [s.strip().lower() for s in re.split(r"[;,|]", str(v))
                    if s.strip()]
        return []
    sector = data.get("sector")
    return {
        "name": data.get("name"),
        "sector": str(sector).strip().lower() if sector else None,
        "stack": lst(data.get("stack")),
        "keywords": lst(data.get("keywords")),
        "synthetic": bool(data.get("synthetic")),
    }


def relevance(register: list[dict], profile: dict | None) -> dict:
    if not profile or not (profile.get("sector") or profile.get("stack")
                           or profile.get("keywords")):
        return {"available": False, "value": None,
                "reason": "no asset profile supplied (sector/stack/"
                          "keywords); relevance unavailable, not zero"}
    scored, unscorable = [], []
    for r in register:
        has_metadata = bool(r["sector"] or r["stack"] or r["tags"]
                            or r["title"] or r["description"])
        item = public_row(r)
        if not has_metadata:
            item["relevance_score"] = None
            item["relevance_note"] = ("unavailable: indicator carries no "
                                      "sector/stack/tag/title/description "
                                      "metadata to match")
            unscorable.append(item)
            continue
        basis = []
        score = 0
        if profile["sector"] and r["sector"] == profile["sector"]:
            score += 40
            basis.append(f"sector match ({profile['sector']}) +40")
        stack_hits = sorted(set(profile["stack"]) & set(r["stack"]))
        if stack_hits:
            pts = min(40, 20 * len(stack_hits))
            score += pts
            basis.append(f"stack matches {stack_hits} +{pts}")
        haystack = " ".join([*(r["tags"] or []), r["title"] or "",
                             r["description"] or ""]).lower()
        kw_hits = [k for k in profile["keywords"] if k in haystack]
        if kw_hits:
            pts = min(20, 10 * len(kw_hits))
            score += pts
            basis.append(f"keyword matches {kw_hits} +{pts}")
        item["relevance_score"] = min(100, score)
        item["relevance_basis"] = basis or ["no profile matches in "
                                            "supplied metadata"]
        scored.append(item)
    scored.sort(key=lambda i: (-i["relevance_score"],
                               i["indicator_defanged"] or ""))
    return {
        "available": True,
        "profile": {k: profile.get(k)
                    for k in ("name", "sector", "stack", "keywords")},
        "method": "sector match 40 + stack match 20 each (cap 40) + "
                  "keyword match 10 each (cap 20), cap 100; keyword "
                  "matching over supplied metadata only",
        "scored": scored,
        "unscorable": unscorable,
    }
