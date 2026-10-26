"""Minimal YAML-subset reader (standard library only).

Supported subset (see docs/yaml-subset.md):
  - One document, top-level mapping.
  - Mappings ``key: value`` and ``key:`` + more-indented block.
  - Sequences ``- item`` and ``- key: value`` (mapping as first item,
    following keys indented to align with that first key).
  - Nested mappings/sequences to any depth, 2-space indentation.
  - Scalars: plain, single-quoted, double-quoted strings; integers;
    floats; true/false; null/~/empty.
  - Inline ``[]``, ``{}``, and inline lists of scalars ``[a, b, c]``.
  - Full-line comments and trailing `` #`` comments.

NOT supported: anchors, aliases, tags, multi-document files, block
scalars (|, >), flow mappings with content, tabs, duplicate keys, and
indentless sequences (sequence items at the same indent as the parent
key). The reader raises ValueError with a line number for all of these.
"""

from __future__ import annotations

import re

_INT_RE = re.compile(r"^[+-]?\d+$")
_FLOAT_RE = re.compile(r"^[+-]?(\d+\.\d*|\.\d+)([eE][+-]?\d+)?$")
_KEY_RE = re.compile(r"^([A-Za-z0-9_][A-Za-z0-9_.\-]*):($|\s+)(.*)$")


class _Line:
    __slots__ = ("indent", "content", "number")

    def __init__(self, indent: int, content: str, number: int) -> None:
        self.indent = indent
        self.content = content
        self.number = number


def _strip_comment(text: str) -> str:
    """Remove a `` #`` comment outside quotes. ``#`` at position 0 also ends the line."""
    in_single = False
    in_double = False
    i = 0
    while i < len(text):
        ch = text[i]
        if ch == "'" and not in_double:
            if in_single and i + 1 < len(text) and text[i + 1] == "'":
                i += 2
                continue
            in_single = not in_single
        elif ch == '"' and not in_double:
            in_double = not in_double
        elif ch == "\\" and in_double:
            i += 2
            continue
        elif ch == "#" and not in_single and not in_double:
            if i == 0 or text[i - 1] in (" ", "\t"):
                return text[:i].rstrip()
        i += 1
    return text.rstrip()


def _lex(text: str) -> list[_Line]:
    lines: list[_Line] = []
    for number, raw in enumerate(text.splitlines(), start=1):
        if "\t" in raw[: len(raw) - len(raw.lstrip())]:
            raise ValueError(f"YAML subset: tab indentation not allowed (line {number})")
        stripped = raw.strip()
        if not stripped or stripped.startswith("#"):
            continue
        indent = len(raw) - len(raw.lstrip(" "))
        content = _strip_comment(raw.strip())
        if not content:
            continue
        lines.append(_Line(indent, content, number))
    return lines


def _parse_scalar(text: str, number: int):
    text = text.strip()
    if text == "" or text in ("null", "Null", "NULL", "~"):
        return None
    if text == "[]":
        return []
    if text == "{}":
        return {}
    if text.startswith("[") and text.endswith("]"):
        inner = text[1:-1].strip()
        if not inner:
            return []
        parts = _split_inline_list(inner, number)
        return [_parse_scalar(part, number) for part in parts]
    if len(text) >= 2 and text[0] == "'" and text[-1] == "'":
        return text[1:-1].replace("''", "'")
    if len(text) >= 2 and text[0] == '"' and text[-1] == '"':
        body = text[1:-1]
        out: list[str] = []
        i = 0
        while i < len(body):
            if body[i] == "\\" and i + 1 < len(body):
                nxt = body[i + 1]
                mapping = {"n": "\n", "t": "\t", "r": "\r", '"': '"', "\\": "\\"}
                if nxt not in mapping:
                    raise ValueError(f"YAML subset: unsupported escape \\{nxt} (line {number})")
                out.append(mapping[nxt])
                i += 2
            else:
                out.append(body[i])
                i += 1
        return "".join(out)
    if text[0] in ("'", '"'):
        raise ValueError(f"YAML subset: unbalanced quote (line {number})")
    low = text.lower()
    if low == "true":
        return True
    if low == "false":
        return False
    if _INT_RE.match(text):
        return int(text)
    if _FLOAT_RE.match(text):
        return float(text)
    return text


def _split_inline_list(inner: str, number: int) -> list[str]:
    parts: list[str] = []
    depth = 0
    in_single = False
    in_double = False
    current: list[str] = []
    i = 0
    while i < len(inner):
        ch = inner[i]
        if ch == "'" and not in_double:
            in_single = not in_single
            current.append(ch)
        elif ch == '"' and not in_single:
            in_double = not in_double
            current.append(ch)
        elif not in_single and not in_double and ch == "[":
            depth += 1
            current.append(ch)
        elif not in_single and not in_double and ch == "]":
            depth -= 1
            current.append(ch)
        elif not in_single and not in_double and depth == 0 and ch == ",":
            parts.append("".join(current).strip())
            current = []
        else:
            current.append(ch)
        i += 1
    if in_single or in_double or depth != 0:
        raise ValueError(f"YAML subset: unbalanced inline list (line {number})")
    tail = "".join(current).strip()
    if tail:
        parts.append(tail)
    return parts


def _is_seq_item(line: _Line) -> bool:
    return line.content == "-" or line.content.startswith("- ")


def _split_key(content: str, number: int):
    match = _KEY_RE.match(content)
    if not match:
        raise ValueError(f"YAML subset: expected 'key: value' (line {number}): {content!r}")
    return match.group(1), match.group(3).strip()


class _Parser:
    def __init__(self, lines: list[_Line]) -> None:
        self.lines = lines
        self.pos = 0

    def parse(self):
        if not self.lines:
            return {}
        value = self._parse_block(self.lines[0].indent)
        if self.pos != len(self.lines):
            line = self.lines[self.pos]
            raise ValueError(f"YAML subset: unexpected content (line {line.number})")
        return value

    def _parse_block(self, indent: int):
        line = self.lines[self.pos]
        if _is_seq_item(line):
            return self._parse_sequence(indent)
        return self._parse_mapping(indent)

    def _parse_mapping(self, indent: int) -> dict:
        mapping: dict = {}
        while self.pos < len(self.lines):
            line = self.lines[self.pos]
            if line.indent != indent or _is_seq_item(line):
                break
            self._parse_mapping_entry(mapping, indent)
        return mapping

    def _parse_mapping_entry(self, mapping: dict, indent: int) -> None:
        line = self.lines[self.pos]
        key, rest = _split_key(line.content, line.number)
        if key in mapping:
            raise ValueError(f"YAML subset: duplicate key {key!r} (line {line.number})")
        self.pos += 1
        if rest != "":
            mapping[key] = _parse_scalar(rest, line.number)
            return
        if self.pos < len(self.lines) and self.lines[self.pos].indent > indent:
            mapping[key] = self._parse_block(self.lines[self.pos].indent)
            return
        if self.pos < len(self.lines) and _is_seq_item(self.lines[self.pos]):
            raise ValueError(
                "YAML subset: indentless sequences are not supported "
                f"(line {self.lines[self.pos].number}); indent sequence items "
                "deeper than their parent key"
            )
        mapping[key] = None

    def _parse_sequence(self, indent: int) -> list:
        items: list = []
        while self.pos < len(self.lines):
            line = self.lines[self.pos]
            if line.indent != indent or not _is_seq_item(line):
                break
            content = line.content[1:].strip()
            number = line.number
            self.pos += 1
            if content == "":
                if self.pos < len(self.lines) and self.lines[self.pos].indent > indent:
                    items.append(self._parse_block(self.lines[self.pos].indent))
                else:
                    items.append(None)
                continue
            match = _KEY_RE.match(content)
            if match:
                mapping: dict = {}
                key, rest = match.group(1), match.group(3).strip()
                if rest != "":
                    mapping[key] = _parse_scalar(rest, number)
                elif self.pos < len(self.lines) and self.lines[self.pos].indent > indent + 2:
                    mapping[key] = self._parse_block(self.lines[self.pos].indent)
                else:
                    mapping[key] = None
                # Continuation keys align at indent + 2.
                while self.pos < len(self.lines):
                    nxt = self.lines[self.pos]
                    if nxt.indent != indent + 2 or _is_seq_item(nxt):
                        break
                    self._parse_mapping_entry(mapping, indent + 2)
                items.append(mapping)
            else:
                items.append(_parse_scalar(content, number))
        return items


def load_yaml(text: str):
    """Parse YAML-subset text into Python objects (dicts, lists, scalars)."""
    return _Parser(_lex(text)).parse()


def load_yaml_file(path: str):
    """Parse a YAML-subset file. Raises ValueError on malformed input."""
    with open(path, "r", encoding="utf-8") as handle:
        return load_yaml(handle.read())
