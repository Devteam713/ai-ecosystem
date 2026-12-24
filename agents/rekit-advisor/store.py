"""Durable client profile store. Local JSON only. Never secrets,
account numbers, keys, or seeds — names, goals, dates, values Erik enters."""
from __future__ import annotations
import json, os, re
from datetime import date
from pathlib import Path

DEFAULT_PATH = Path(__file__).parent / "data" / "profile.json"
_SECRETISH = re.compile(r"(seed phrase|private key|password|api[_ -]?key|secret)", re.I)

def _guard(text: str) -> None:
    if _SECRETISH.search(text or ""):
        raise ValueError("refusing to store secret-like text")

def default_profile() -> dict:
    return {
        "risk_tolerance": None,
        "goals": [{
            "name": "House down payment + closing",
            "target_amount": None,  # Erik sets: down payment + closing on a $789,000 property
            "target_date": None, "priority": 1, "saved_amount": 0,
            "note": "$789,000 is the property price, not the savings target. "
                    "Set target_amount to down payment + closing costs.",
        }],
        "notes": [], "manual_assets": [], "manual_debts": [], "vault": [],
        "planner_inputs": {},
    }

class Store:
    def __init__(self, path=None):
        self.path = Path(path or os.environ.get("REKIT_ADVISOR_PROFILE", DEFAULT_PATH))
        if self.path.exists():
            self.data = {**default_profile(), **json.loads(self.path.read_text())}
        else:
            self.data = default_profile()
    def save(self):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.path.with_suffix(".tmp")
        tmp.write_text(json.dumps(self.data, indent=2))
        tmp.replace(self.path)
    # goals / notes
    def add_goal(self, name, target_amount=None, target_date=None, priority=2, saved_amount=0, note=""):
        _guard(name + note)
        g = {"name": name, "target_amount": target_amount, "target_date": target_date,
             "priority": priority, "saved_amount": saved_amount, "note": note}
        self.data["goals"] = [x for x in self.data["goals"] if x["name"] != name] + [g]
        self.save(); return g
    def add_note(self, text, on=None):
        _guard(text)
        n = {"date": on or date.today().isoformat(), "text": text}
        self.data["notes"].append(n); self.save(); return n
    def set_risk(self, level):
        self.data["risk_tolerance"] = level; self.save()
    # manual assets: wallet = address+label only, keys/seeds refused
    def add_asset(self, name, kind, value, valued_on=None, source="", address=None):
        _guard(name + source)
        if address and len(address) > 80:
            raise ValueError("address looks too long — never enter keys/seeds")
        a = {"name": name, "kind": kind, "value": float(value),
             "valued_on": valued_on or date.today().isoformat(),
             "source": source, "address": address}
        self.data["manual_assets"] = [x for x in self.data["manual_assets"] if x["name"] != name] + [a]
        self.save(); return a
    def add_debt(self, name, balance, apr=None, minimum=None, due_day=None):
        _guard(name)
        d = {"name": name, "balance": float(balance), "apr": apr,
             "minimum": minimum, "due_day": due_day}
        self.data["manual_debts"] = [x for x in self.data["manual_debts"] if x["name"] != name] + [d]
        self.save(); return d
    def add_vault_doc(self, name, doc_type, path, on=None):
        _guard(name)
        v = {"name": name, "type": doc_type, "path": path,
             "date": on or date.today().isoformat()}
        self.data["vault"] = [x for x in self.data["vault"] if x["name"] != name] + [v]
        self.save(); return v
