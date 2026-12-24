"""Consistency checker: scan supplied text/CSS files for hex colors and
font-family declarations, flag anything off-brand vs the register tokens.

Textual scan only: it reads the files given, renders nothing, and cannot
see colors/fonts inside images, scripts that build styles at runtime, or
inherited values. That limit is stated in every result.
"""
from __future__ import annotations
import re
from collections import Counter
from pathlib import Path
from .tokens import normalize_hex, validate_tokens

_HEX_IN_TEXT = re.compile(r"#(?:[0-9a-fA-F]{8}|[0-9a-fA-F]{6}|[0-9a-fA-F]{3})\b")
_FONT_FAMILY = re.compile(r"font-family\s*:\s*([^;}{]+)", re.IGNORECASE)
_GENERIC = {"serif", "sans-serif", "monospace", "cursive", "fantasy",
            "system-ui", "inherit", "initial", "unset"}


def _families(declaration: str) -> list[str]:
    out = []
    for part in declaration.split(","):
        name = part.strip().strip("'\"").strip()
        if name and name.lower() not in _GENERIC and not name.startswith("var("):
            out.append(name)
    return out


def check_text(text: str, tokens: dict | None, source: str = "<text>") -> dict:
    v = validate_tokens(tokens)
    if not v["available"]:
        return {"available": False, "reason": v["reason"], "source": source}
    brand_colors = set(v["colors"].values())
    # Font token values may be stacks ("Inter, sans-serif"); every named
    # family in a stack counts as on-brand.
    brand_fonts = {f.lower() for stack in v["fonts"].values()
                   for f in _families(stack)}
    found_colors = Counter()
    for m in _HEX_IN_TEXT.finditer(text):
        try:
            found_colors[normalize_hex(m.group(0))] += 1
        except ValueError:
            continue
    found_fonts = Counter()
    for m in _FONT_FAMILY.finditer(text):
        for fam in _families(m.group(1)):
            found_fonts[fam] += 1
    off_colors = {c: n for c, n in sorted(found_colors.items())
                  if c not in brand_colors}
    off_fonts = {f: n for f, n in sorted(found_fonts.items())
                 if f.lower() not in brand_fonts}
    return {"available": True, "source": source,
            "colors_found": dict(sorted(found_colors.items())),
            "off_brand_colors": off_colors,
            "fonts_found": dict(sorted(found_fonts.items())),
            "off_brand_fonts": off_fonts,
            "brand_color_tokens": v["colors"], "brand_fonts": sorted(brand_fonts),
            "consistent": not off_colors and not off_fonts,
            "limit": "textual scan of supplied files only; colors/fonts in "
                     "images or runtime-generated styles are not seen"}


def check_files(paths, tokens: dict | None) -> dict:
    results = []
    for p in paths:
        text = Path(p).read_text(errors="replace")
        results.append(check_text(text, tokens, source=str(p)))
    if any(not r["available"] for r in results):
        return {"available": False,
                "reason": next(r["reason"] for r in results if not r["available"]),
                "files": results}
    return {"available": True, "file_count": len(results),
            "consistent": all(r["consistent"] for r in results),
            "off_brand_color_total": sum(len(r["off_brand_colors"]) for r in results),
            "off_brand_font_total": sum(len(r["off_brand_fonts"]) for r in results),
            "files": results}
