"""Dependency gate for the ai-ecosystem repo: prove zero third-party imports.

The project is intentionally stdlib-only (``pyproject.toml`` declares
``dependencies = []``). This script walks every ``*.py`` file under the repo
root, parses each file's static imports with :mod:`ast`, and fails if any
import's top-level module is neither:

- a Python standard-library module (``sys.stdlib_module_names``), nor
- a first-party package (a top-level directory of this repo that contains
  an ``__init__.py``, or a top-level ``*.py`` module of this repo).

Relative imports (``from . import ...``) are always allowed: they can only
refer to first-party code. Dynamic imports (``importlib.import_module`` with
a computed name) are NOT detected by static parsing; that is a documented
limitation, and ``grep -rn "import_module"`` is the manual companion check.

Usage (from the repo root)::

    python3 tools/import_scan.py [repo-root]

Exit code 0 means every scanned file passed; exit code 1 lists each
violation as ``path:line: imported top-level module`` and fails.
"""

from __future__ import annotations

import ast
import sys
from pathlib import Path

SKIP_DIRS = {".git", "__pycache__", ".venv", "venv", "node_modules"}


def first_party_roots(root: Path) -> set[str]:
    """Top-level package/module names that belong to this repo."""
    roots = set()
    for child in root.iterdir():
        if child.is_dir() and (child / "__init__.py").exists():
            roots.add(child.name)
        elif child.is_file() and child.suffix == ".py":
            roots.add(child.stem)
    return roots


def iter_py_files(root: Path):
    for path in sorted(root.rglob("*.py")):
        if any(part in SKIP_DIRS for part in path.parts):
            continue
        yield path


def violations_in(path: Path, allowed: set[str]) -> list[str]:
    """Return ``path:line: module`` strings for disallowed static imports."""
    try:
        tree = ast.parse(path.read_text(encoding="utf-8"))
    except (SyntaxError, UnicodeDecodeError) as exc:
        return [f"{path}:{getattr(exc, 'lineno', '?')}: unparsable file ({exc})"]
    found: list[str] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                top = alias.name.split(".")[0]
                if top not in allowed:
                    found.append(f"{path}:{node.lineno}: import {top}")
        elif isinstance(node, ast.ImportFrom):
            if node.level:  # relative import: first-party by construction
                continue
            if node.module:
                top = node.module.split(".")[0]
                if top not in allowed:
                    found.append(f"{path}:{node.lineno}: from {top} import ...")
    return found


def main(argv: list[str]) -> int:
    root = Path(argv[1]).resolve() if len(argv) > 1 else Path(__file__).resolve().parent.parent
    allowed = set(sys.stdlib_module_names) | first_party_roots(root)
    files = list(iter_py_files(root))
    all_violations: list[str] = []
    for path in files:
        all_violations.extend(violations_in(path, allowed))
    if all_violations:
        print(f"import_scan: FAIL — {len(all_violations)} third-party import(s):")
        for violation in all_violations:
            print(f"  {violation}")
        return 1
    print(f"import_scan: PASS — {len(files)} Python files, stdlib + first-party only")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
