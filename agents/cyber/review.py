"""Code security review — local files only, never writes.

Reads local code ONLY through ``tools.workspace_reader.WorkspaceReader``
(root-confined: paths outside the root, including via symlinks, raise
ValueError). Flags secret-like patterns, unsafe patterns, and
injection sinks, and proposes fixes as real unified diffs via
``tools.patch_proposer.propose_patch``. ``apply_patch`` is used only
in memory for previews. This module never writes a file; the human
applies any diff.

Local-only: no network access and no authorization entry is needed,
but the root confinement of the reader is mandatory.
"""

from __future__ import annotations

import re

from tools.patch_proposer.proposer import PatchProposal, apply_patch, propose_patch

# (category, severity, compiled pattern, fix hint, fixable replacement)
# A fixable entry gives a (pattern, replacement) pair for propose_fix;
# unfixable findings carry only a hint and no automatic diff.
_SECRET_RE = re.compile(
    r"(?i)(api[_-]?key|secret|password|passwd|pwd|token)\s*=\s*"
    r"['\"][^'\"]{8,}['\"]"
)
_PRIVATE_KEY_RE = re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----")
_AWS_KEY_RE = re.compile(r"AKIA[0-9A-Z]{16}")

_CHECKS = [
    ("secret_in_code", "high", _SECRET_RE,
     "Move the secret to an environment variable or secret store; "
     "rotate it if it was ever committed.", None),
    ("secret_in_code", "critical", _PRIVATE_KEY_RE,
     "Remove the private key from source; rotate it immediately.", None),
    ("secret_in_code", "critical", _AWS_KEY_RE,
     "Remove the access key from source; rotate it immediately.", None),
    ("unsafe_eval_exec", "high", re.compile(r"\b(eval|exec)\s*\("),
     "Avoid eval/exec on untrusted input; parse data explicitly "
     "(e.g. ast.literal_eval for literals, a parser for structured data).", None),
    ("unsafe_shell", "high", re.compile(r"shell\s*=\s*True"),
     "Run commands without a shell (argument list, shell=False).",
     (re.compile(r"shell\s*=\s*True"), "shell=False")),
    ("unsafe_shell", "medium", re.compile(r"\bos\.system\s*\("),
     "Use subprocess with an argument list and shell=False instead of "
     "os.system.", None),
    ("unsafe_deserialization", "high", re.compile(r"\bpickle\.loads?\s*\("),
     "Never unpickle untrusted data; use a safe format (JSON) instead.", None),
    ("unsafe_yaml_load", "high", re.compile(r"\byaml\.load\s*\("),
     "Use yaml.safe_load instead of yaml.load.", None),
    ("weak_hash", "low", re.compile(r"\bhashlib\.(md5|sha1)\s*\("),
     "Use SHA-256 or stronger for integrity; use a slow KDF for "
     "passwords.", None),
    ("sql_string_formatting", "high",
     re.compile(r"\.execute\s*\([^)]*(f['\"]|%|format\()"),
     "Use parameterized queries; never format user input into SQL.", None),
    ("sql_string_formatting", "medium",
     re.compile(r"(?i)SELECT\s+.*\+\s*"),
     "Check for string-built SQL; use parameterized queries.", None),
    ("injection_sink", "medium",
     re.compile(r"\bsubprocess\.(call|run|Popen)\s*\("),
     "If any argument comes from input, pass an argument list with "
     "shell=False and validate the input.", None),
]


def review_text(text: str, file_path: str = "") -> list[dict]:
    """Flag findings in ``text`` (pure function; no I/O)."""
    findings: list[dict] = []
    for line_no, line in enumerate(text.splitlines(), start=1):
        for category, severity, pattern, hint, fix in _CHECKS:
            if pattern.search(line):
                findings.append({
                    "file": file_path,
                    "line": line_no,
                    "category": category,
                    "severity": severity,
                    "evidence": line.strip()[:200],
                    "fix": hint,
                    "fixable": fix is not None,
                })
                break  # one finding per line keeps reports readable
    return findings


def review_file(reader, rel_path: str) -> list[dict]:
    """Review a workspace file through the root-confined reader."""
    return review_text(reader.read_text(rel_path), file_path=rel_path)


def propose_fix_for_line(original: str, file_path: str, line_no: int) -> PatchProposal | None:
    """Build a diff replacing one fixable line, or None if not fixable.

    Only the mechanical replacements in _CHECKS (currently shell=True
    -> shell=False) produce a diff. Everything else is hint-only: the
    agent must not invent a "fix" that changes program meaning.
    """
    lines = original.splitlines()
    if not (1 <= line_no <= len(lines)):
        raise ValueError("line number out of range")
    line = lines[line_no - 1]
    for _category, _severity, _pattern, _hint, fix in _CHECKS:
        if fix is None:
            continue
        pattern, replacement = fix
        if pattern.search(line):
            new_lines = list(lines)
            new_lines[line_no - 1] = pattern.sub(replacement, line)
            return propose_patch(file_path, original, "\n".join(new_lines))
    return None


def proposals_for_file(reader, rel_path: str) -> list[PatchProposal]:
    """One diff per fixable finding in a file; the file is untouched."""
    original = reader.read_text(rel_path)
    proposals = []
    for finding in review_text(original, file_path=rel_path):
        if finding["fixable"]:
            proposal = propose_fix_for_line(original, rel_path, finding["line"])
            if proposal is not None:
                proposals.append(proposal)
    return proposals


def preview_patch(original: str, diff: str) -> str:
    """Apply a diff in memory only, for preview. Never writes."""
    return apply_patch(original, diff)
