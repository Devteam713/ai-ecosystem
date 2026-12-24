"""Color/typography design tokens: validation + CSS-variable / JSON export."""
from __future__ import annotations
import re

_HEX = re.compile(r"^#(?:[0-9a-fA-F]{3}|[0-9a-fA-F]{6}|[0-9a-fA-F]{8})$")
_NAME = re.compile(r"^[a-zA-Z][a-zA-Z0-9_-]*$")


def normalize_hex(value: str) -> str:
    """'#AbC' -> '#aabbcc'; raises ValueError on anything not a hex color."""
    v = str(value).strip()
    if not _HEX.match(v):
        raise ValueError(f"not a hex color: {value!r} (expected #rgb, #rrggbb or #rrggbbaa)")
    v = v[1:].lower()
    if len(v) == 3:
        v = "".join(c * 2 for c in v)
    return "#" + v


def validate_tokens(tokens: dict | None) -> dict:
    """Return {colors, fonts, typography, errors}; bad entries are named,
    never silently fixed or dropped without a record."""
    if not tokens:
        return {"available": False, "reason": "no 'tokens' object in register",
                "colors": {}, "fonts": {}, "typography": {}, "errors": []}
    out = {"available": True, "colors": {}, "fonts": {}, "typography": {},
           "errors": []}
    for name, value in (tokens.get("colors") or {}).items():
        if not _NAME.match(str(name)):
            out["errors"].append(f"color name {name!r} is not a valid token name")
            continue
        try:
            out["colors"][name] = normalize_hex(value)
        except ValueError as e:
            out["errors"].append(f"color {name!r}: {e}")
    for group in ("fonts", "typography"):
        for name, value in (tokens.get(group) or {}).items():
            if not _NAME.match(str(name)):
                out["errors"].append(f"{group} name {name!r} is not a valid token name")
            elif not str(value).strip():
                out["errors"].append(f"{group} {name!r} has an empty value")
            else:
                out[group][name] = str(value).strip()
    return out


def tokens_json(tokens: dict | None) -> dict:
    v = validate_tokens(tokens)
    return {"available": v["available"],
            **({"reason": v["reason"]} if not v["available"] else {}),
            "tokens": {"colors": v["colors"], "fonts": v["fonts"],
                       "typography": v["typography"]},
            "errors": v["errors"]}


def _css_var(prefix: str, name: str) -> str:
    return "--" + prefix + "-" + re.sub(r"([a-z0-9])([A-Z])", r"\1-\2", name) \
        .replace("_", "-").lower()


def tokens_css(tokens: dict | None) -> dict:
    """CSS custom properties. Returns dict with 'css' text so the CLI can
    emit JSON by default and raw CSS only on explicit --format css."""
    v = validate_tokens(tokens)
    if not v["available"]:
        return {"available": False, "reason": v["reason"], "css": None,
                "errors": []}
    lines = [":root {"]
    for name in sorted(v["colors"]):
        lines.append(f"  {_css_var('color', name)}: {v['colors'][name]};")
    for name in sorted(v["fonts"]):
        lines.append(f"  {_css_var('font', name)}: {v['fonts'][name]};")
    for name in sorted(v["typography"]):
        lines.append(f"  {_css_var('type', name)}: {v['typography'][name]};")
    lines.append("}")
    return {"available": True, "css": "\n".join(lines) + "\n",
            "token_counts": {k: len(v[k]) for k in ("colors", "fonts", "typography")},
            "errors": v["errors"]}
