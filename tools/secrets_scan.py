"""Secrets gate for the ai-ecosystem repo: prove no secret is baked in.

Provider keys must come from environment variables at runtime only. This
script walks every text file under the repo root and fails if it finds
anything shaped like a real credential:

- PEM private-key headers.
- Known provider-key shapes (OpenAI-style, Anthropic-style, xAI-style).
- ``Bearer`` tokens.
- Assignments to a ``*KEY`` / ``*SECRET*`` / ``*TOKEN*`` / ``*PASSWORD*``
  name with a substantial quoted value.

Findings print as ``path:line: pattern`` only. Values are never printed,
so the scan output itself is safe to paste anywhere.

Deliberately NOT findings (placeholders and explicitly-fake canaries):

- Placeholder values: ``<...>``, ``redacted``, ``your-...``, ``example``,
  ``changeme``, ``xxx``, ``operator...``, ``${...}`` interpolation, empty.
- Values containing the marker ``FAKE``: test canaries that are
  explicitly fake (for example the proof-run canary tokens). Those are
  counted separately and reported, not failed on.

The scanner skips its own file (its pattern literals are not credentials,
and self-matching is impossible by construction: every pattern needs a
long run of key characters after its prefix, which the literals lack),
plus ``.git``, ``__pycache__``, virtualenvs, and ``node_modules``.

Usage (from the repo root)::

    python3 tools/secrets_scan.py [repo-root]

Exit code 0 means no finding; exit code 1 lists each finding.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

SKIP_DIRS = {".git", "__pycache__", ".venv", "venv", "node_modules"}
SKIP_FILES = {"secrets_scan.py"}

# Pattern name -> compiled regex. Every pattern matches a value shape, and
# the report prints the pattern name only, never the matched text.
PATTERNS = {
    "pem_private_key": re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----"),
    "openai_style_key": re.compile(r"sk-[A-Za-z0-9_\-]{16,}"),
    "anthropic_style_key": re.compile(r"sk-ant-[A-Za-z0-9_\-]{16,}"),
    "xai_style_key": re.compile(r"xai-[A-Za-z0-9_\-]{16,}"),
    "bearer_token": re.compile(r"Bearer [A-Za-z0-9._\-]{16,}"),
    "credential_assignment": re.compile(
        r"(API_KEY|APIKEY|SECRET|TOKEN|PASSWORD|PASSWD)\s*[:=]\s*"
        r"[\"']([^\"'\s]{8,})[\"']"
    ),
}

PLACEHOLDER_MARKERS = (
    "<",
    ">",
    "redacted",
    "placeholder",
    "your-",
    "example",
    "changeme",
    "xxx",
    "operator",
    "${",
)


def _is_placeholder(value: str) -> bool:
    lowered = value.lower()
    return any(marker in lowered for marker in PLACEHOLDER_MARKERS)


def _is_explicit_fake(value: str) -> bool:
    return "fake" in value.lower()


def scan_file(path: Path) -> tuple[list[str], int]:
    """Return (findings, explicitly-fake skipped count) for one file."""
    findings: list[str] = []
    fake_skipped = 0
    if path.name == ".env":
        return [f"{path}:0: real_dotenv_file"], 0
    try:
        text = path.read_text(encoding="utf-8")
    except (UnicodeDecodeError, OSError):
        return [], 0
    for lineno, line in enumerate(text.splitlines(), start=1):
        for name, pattern in PATTERNS.items():
            for match in pattern.finditer(line):
                value = match.group(2) if name == "credential_assignment" else match.group(0)
                if _is_explicit_fake(value):
                    fake_skipped += 1
                    continue
                if name == "credential_assignment" and _is_placeholder(value):
                    continue
                findings.append(f"{path}:{lineno}: {name}")
    return findings, fake_skipped


def iter_files(root: Path):
    for path in sorted(root.rglob("*")):
        if not path.is_file():
            continue
        if any(part in SKIP_DIRS for part in path.parts):
            continue
        if path.name in SKIP_FILES:
            continue
        yield path


def main(argv=None) -> int:
    root = Path(argv[1] if argv and len(argv) > 1 else ".").resolve()
    all_findings: list[str] = []
    fake_skipped = 0
    scanned = 0
    for path in iter_files(root):
        scanned += 1
        findings, skipped = scan_file(path)
        all_findings.extend(findings)
        fake_skipped += skipped
    for finding in all_findings:
        print(finding)
    print(
        f"scanned {scanned} files, {len(all_findings)} findings, "
        f"{fake_skipped} explicitly-fake values skipped"
    )
    return 1 if all_findings else 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
