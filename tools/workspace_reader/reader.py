"""Root-confined workspace reader.

Every path is resolved (symlinks included) and must stay inside the
configured root. Anything outside raises ValueError. The reader only
reads; it never writes.
"""

from __future__ import annotations

from pathlib import Path


class WorkspaceReader:
    def __init__(self, root: str) -> None:
        self.root = Path(root).resolve()

    def _resolve(self, rel_path: str) -> Path:
        candidate = Path(rel_path)
        if candidate.is_absolute():
            resolved = candidate.resolve()
        else:
            resolved = (self.root / candidate).resolve()
        if resolved != self.root and self.root not in resolved.parents:
            raise ValueError("path outside workspace root")
        return resolved

    def read_text(self, rel_path: str) -> str:
        path = self._resolve(rel_path)
        if not path.is_file():
            raise FileNotFoundError(f"no such file: {rel_path}")
        return path.read_text(encoding="utf-8")

    def list_dir(self, rel_path: str = "") -> list[str]:
        path = self._resolve(rel_path)
        if not path.is_dir():
            raise NotADirectoryError(f"not a directory: {rel_path}")
        return sorted(p.name for p in path.iterdir())
