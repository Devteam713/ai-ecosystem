"""Load a user-supplied JSON register.

Schema (all sections optional; a missing section is reported
unavailable, never invented):

{
  "_synthetic": true,                    // optional sample-data label
  "as_of": "2026-12-24",                 // optional default as-of date
  "contracts":   [{"id","title","parties":[...],"start_date","end_date",
                   "renewal_date","notice_days","status","value"}],
  "obligations": [{"id","title","contract_id","owner","due_date",
                   "status","recurrence"}],
  "checklists":  [{"id","title","run_date","owner",
                   "items":[{"label","status": pass|fail|na|pending}]}],
  "documents":   [{"id","title","version","location","updated_date",
                   "owner"}],
  "risks":       [{"id","title","category","likelihood":1-5,
                   "impact":1-5,"owner","status","mitigation"}]
}

Dates are ISO YYYY-MM-DD. Unparseable dates are counted and treated as
missing for that field, never guessed.
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path

SECTIONS = ("contracts", "obligations", "checklists", "documents", "risks")


class IngestError(ValueError):
    pass


def parse_date(value) -> date | None:
    if value is None or value == "":
        return None
    if isinstance(value, date):
        return value
    try:
        return date.fromisoformat(str(value).strip()[:10])
    except ValueError:
        return None


def unavailable(reason: str) -> dict:
    return {"value": None, "available": False, "reason": reason}


@dataclass
class Register:
    data: dict
    synthetic: bool = False
    as_of: date | None = None
    parse_errors: list = field(default_factory=list)

    def section(self, name: str) -> list | None:
        """List for a section, or None if absent/not a list (unavailable)."""
        value = self.data.get(name)
        return value if isinstance(value, list) else None

    def coverage(self) -> dict:
        counts, missing = {}, []
        for name in SECTIONS:
            rows = self.section(name)
            if rows is None:
                counts[name] = None
                missing.append(name)
            else:
                counts[name] = len(rows)
        return {
            "synthetic": self.synthetic,
            "data_label": ("SYNTHETIC SAMPLE DATA - generated example, not "
                           "Erik's or any real organisation's records"
                           if self.synthetic else
                           "user-supplied register (provenance not verified)"),
            "as_of_in_file": self.as_of.isoformat() if self.as_of else None,
            "section_counts": counts,
            "missing_sections": missing,
            "parse_errors": self.parse_errors,
        }


def load_register(path) -> Register:
    p = Path(path)
    if not p.is_file():
        raise IngestError(f"file not found: {path}")
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, UnicodeDecodeError) as e:
        raise IngestError(f"not valid JSON: {e}") from e
    if not isinstance(data, dict):
        raise IngestError("register must be a JSON object with sections: "
                          + ", ".join(SECTIONS))
    unknown = sorted(set(data) - set(SECTIONS) - {"_synthetic", "as_of",
                                                  "label", "notes"})
    reg = Register(
        data=data,
        synthetic=bool(data.get("_synthetic")) or
        "SYNTHETIC" in str(data.get("label", "")).upper(),
        as_of=parse_date(data.get("as_of")),
    )
    if unknown:
        reg.parse_errors.append(f"unknown top-level keys ignored: {unknown}")
    for name in SECTIONS:
        rows = data.get(name)
        if rows is not None and not isinstance(rows, list):
            reg.parse_errors.append(f"section '{name}' is not a list; "
                                    "treated as unavailable")
        elif isinstance(rows, list):
            for i, row in enumerate(rows):
                if not isinstance(row, dict):
                    reg.parse_errors.append(
                        f"{name}[{i}] is not an object; skipped in analysis")
    return reg


def rows(reg: Register, name: str) -> list[dict]:
    """Dict rows of a section (empty if section missing)."""
    section = reg.section(name)
    if section is None:
        return []
    return [r for r in section if isinstance(r, dict)]


def resolve_as_of(reg: Register, as_of=None) -> date:
    """Explicit --as-of wins, then the file's as_of, then today."""
    parsed = parse_date(as_of)
    if as_of and parsed is None:
        raise IngestError(f"invalid --as-of date: {as_of!r} (want YYYY-MM-DD)")
    return parsed or reg.as_of or date.today()
