"""Patch proposer: proposals as real unified diffs, plus a pure applier.

``propose_patch`` builds a unified diff (difflib) between original and
replacement text. ``apply_patch`` parses that diff and applies it to
the original text in memory, raising ValueError if any context or
removed line does not match — so a diff that does not apply cleanly
is never silently accepted. Neither function writes files: applying a
patch to disk is a separate, human-approved step outside this module.
"""

from __future__ import annotations

import difflib
import re
from dataclasses import dataclass

_HUNK_RE = re.compile(r"^@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@")
_GIT_HEADER = ("diff --git ", "index ", "--- ", "+++ ")


@dataclass
class PatchProposal:
    file_path: str
    original: str
    replacement: str
    diff: str


def propose_patch(file_path: str, original: str, replacement: str) -> PatchProposal:
    diff = "\n".join(
        difflib.unified_diff(
            original.splitlines(),
            replacement.splitlines(),
            fromfile=f"a/{file_path}",
            tofile=f"b/{file_path}",
            lineterm="",
        )
    )
    return PatchProposal(
        file_path=file_path, original=original, replacement=replacement, diff=diff
    )


def apply_patch(original_text: str, diff: str) -> str:
    """Apply a unified diff to original_text. Pure text, never writes.

    Returns the patched text. Raises ValueError if the diff is malformed
    or any hunk does not match the original (context/removal mismatch,
    out-of-range hunk, or trailing garbage).
    """
    original_lines = original_text.splitlines()
    result: list[str] = []
    lines = diff.splitlines()
    index = 0
    cursor = 0  # next original line not yet copied (0-based)
    while index < len(lines):
        line = lines[index]
        if line.startswith(_GIT_HEADER) or line.startswith("---") or line.startswith("+++"):
            index += 1
            continue
        match = _HUNK_RE.match(line)
        if not match:
            raise ValueError(f"unexpected diff line: {line!r}")
        old_start = int(match.group(1))
        old_count = int(match.group(2)) if match.group(2) is not None else 1
        index += 1
        hunk_start = old_start - 1 if old_count or old_start else 0
        if hunk_start < cursor or hunk_start > len(original_lines):
            raise ValueError("hunk start out of range")
        result.extend(original_lines[cursor:hunk_start])
        cursor = hunk_start
        while index < len(lines) and not lines[index].startswith("@@"):
            hunk_line = lines[index]
            if hunk_line.startswith(" "):
                if cursor >= len(original_lines) or original_lines[cursor] != hunk_line[1:]:
                    raise ValueError("context line does not match original")
                result.append(original_lines[cursor])
                cursor += 1
            elif hunk_line.startswith("-"):
                if cursor >= len(original_lines) or original_lines[cursor] != hunk_line[1:]:
                    raise ValueError("removed line does not match original")
                cursor += 1
            elif hunk_line.startswith("+"):
                result.append(hunk_line[1:])
            elif hunk_line == "":
                # difflib never emits bare empty lines inside a hunk for
                # non-empty originals; treat as malformed, not as context.
                raise ValueError("malformed hunk line")
            else:
                raise ValueError(f"malformed hunk line: {hunk_line!r}")
            index += 1
        # A hunk with old_count == 0 (pure insertion) is allowed; the
        # cursor math above already handles it.
    result.extend(original_lines[cursor:])
    patched = "\n".join(result)
    if original_text.endswith("\n") or result:
        # Preserve a trailing newline iff the original had one and the
        # patched content is non-empty; difflib output is line-based.
        if original_text.endswith("\n") and patched:
            patched += "\n"
    return patched
