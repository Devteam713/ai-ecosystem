"""Dataset interface (in-memory records + JSON file helpers)."""

from __future__ import annotations

import json
from dataclasses import dataclass, field


@dataclass
class Dataset:
    name: str
    records: list = field(default_factory=list)

    def save_json(self, path: str) -> None:
        with open(path, "w", encoding="utf-8") as handle:
            json.dump({"name": self.name, "records": self.records}, handle, indent=2)

    @classmethod
    def load_json(cls, path: str) -> "Dataset":
        with open(path, "r", encoding="utf-8") as handle:
            data = json.load(handle)
        return cls(name=data.get("name", ""), records=data.get("records", []))
