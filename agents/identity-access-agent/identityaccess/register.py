"""Persistent account/access register + recertification campaigns.
References only: every stored string passes the secrets guard.
Recertification decisions are TRACKING records -- this agent never
connects to an identity provider and never approves/revokes access in
any real system; an authorized admin executes decisions there."""
from __future__ import annotations

import json
from datetime import date
from pathlib import Path

from .ingest import parse_bool, parse_date
from .secrets_guard import scan_record, scan_value

ACCOUNT_FIELDS = ["account_id", "username", "system", "owner",
                  "owner_status", "account_type", "privileged", "shared",
                  "mfa_enabled", "mfa_method", "last_login", "created_at",
                  "status", "reviewer", "last_review", "notes"]


class RegisterError(ValueError):
    pass


def _empty():
    return {"version": 1, "accounts": [], "campaigns": []}


def load_register(path) -> dict:
    p = Path(path)
    if not p.exists():
        return _empty()
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
    except json.JSONDecodeError as e:
        raise RegisterError(f"register is not valid JSON: {e.msg}") from None
    if not isinstance(data, dict) or "accounts" not in data:
        raise RegisterError("register file has unexpected shape")
    data.setdefault("campaigns", [])
    # A hand-edited register gets the same refusal as any other input.
    for i, acct in enumerate(data["accounts"], start=1):
        scan_record({k: v for k, v in acct.items() if v is not None}, row=i)
    return data


def save_register(path, data) -> None:
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")


def add_account(data: dict, fields: dict) -> dict:
    unknown = set(fields) - set(ACCOUNT_FIELDS)
    if unknown:
        raise RegisterError(f"unknown account fields: "
                            f"{', '.join(sorted(unknown))}; valid: "
                            f"{', '.join(ACCOUNT_FIELDS)}")
    scan_record({k: v for k, v in fields.items() if v is not None})
    acct = {k: fields.get(k) for k in ACCOUNT_FIELDS}
    if not (acct["account_id"] or acct["username"]):
        raise RegisterError("account_id or username reference is required")
    if not acct["system"]:
        raise RegisterError("system is required (which system this "
                            "account reference belongs to)")
    for k in ("privileged", "shared", "mfa_enabled"):
        acct[k] = parse_bool(acct[k])
    for k in ("last_login", "created_at", "last_review"):
        if acct[k] is not None:
            parsed = parse_date(acct[k])
            if parsed is None:
                raise RegisterError(f"{k} is not a parseable date")
            acct[k] = parsed.isoformat()
    acct["status"] = acct["status"] or "active"
    key = (str(acct["account_id"] or acct["username"]).lower(),
           str(acct["system"]).lower())
    for existing in data["accounts"]:
        ekey = (str(existing.get("account_id") or
                    existing.get("username")).lower(),
                str(existing.get("system")).lower())
        if ekey == key:
            raise RegisterError("duplicate account reference for that "
                                "system already in register")
    data["accounts"].append(acct)
    return acct


def list_accounts(data: dict, system=None, privileged_only=False) -> list:
    out = data["accounts"]
    if system:
        out = [a for a in out
               if (a.get("system") or "").lower() == system.lower()]
    if privileged_only:
        out = [a for a in out if a.get("privileged")]
    return out


def remove_account(data: dict, account_ref: str, system: str) -> dict:
    scan_value(account_ref, field="account_id")
    for i, a in enumerate(data["accounts"]):
        ref = a.get("account_id") or a.get("username")
        if str(ref).lower() == account_ref.lower() and \
                str(a.get("system")).lower() == system.lower():
            return data["accounts"].pop(i)
    raise RegisterError("account reference not found in register")


# --- recertification campaigns (approve/revoke TRACKING only) ---

def create_campaign(data: dict, name: str, scope: str = "all",
                    due: str | None = None, created: date | None = None
                    ) -> dict:
    scan_value(name, field="campaign_name")
    if any(c["name"].lower() == name.lower() for c in data["campaigns"]):
        raise RegisterError(f"campaign '{name}' already exists")
    if due is not None and parse_date(due) is None:
        raise RegisterError("due is not a parseable date")
    accounts = [a for a in data["accounts"]
                if (a.get("status") or "active").lower()
                not in {"disabled", "inactive", "deleted"}]
    if scope == "privileged":
        accounts = [a for a in accounts if a.get("privileged")]
    elif scope.startswith("system:"):
        wanted = scope.split(":", 1)[1].strip().lower()
        accounts = [a for a in accounts
                    if (a.get("system") or "").lower() == wanted]
    elif scope != "all":
        raise RegisterError("scope must be all, privileged, or system:<name>")
    if not accounts:
        raise RegisterError("no register accounts match that scope; "
                            "add accounts first")
    campaign = {
        "name": name, "scope": scope,
        "created": (created or date.today()).isoformat(),
        "due": parse_date(due).isoformat() if due else None,
        "note": "decision tracking only; an authorized admin executes "
                "revocations in the real system",
        "items": [{
            "account": a.get("account_id") or a.get("username"),
            "system": a.get("system"), "owner": a.get("owner"),
            "privileged": bool(a.get("privileged")),
            "reviewer": a.get("reviewer"),
            "decision": "pending", "decided_by": None,
            "decided_on": None, "decision_note": None,
        } for a in accounts],
    }
    data["campaigns"].append(campaign)
    return campaign


def _find_campaign(data, name):
    for c in data["campaigns"]:
        if c["name"].lower() == name.lower():
            return c
    raise RegisterError(f"campaign '{name}' not found")


def decide(data: dict, campaign: str, account_ref: str, decision: str,
           decided_by: str, system: str | None = None,
           note: str | None = None, on: date | None = None) -> dict:
    if decision not in {"approve", "revoke"}:
        raise RegisterError("decision must be approve or revoke")
    scan_value(decided_by, field="reviewer")
    if note:
        scan_value(note, field="decision_note")
    camp = _find_campaign(data, campaign)
    matches = [i for i in camp["items"]
               if str(i["account"]).lower() == account_ref.lower()
               and (system is None
                    or str(i["system"]).lower() == system.lower())]
    if not matches:
        raise RegisterError("account reference is not in this campaign")
    if len(matches) > 1:
        raise RegisterError("account reference matches multiple systems; "
                            "pass --system to disambiguate")
    item = matches[0]
    item.update(decision="approved" if decision == "approve" else "revoke",
                decided_by=decided_by,
                decided_on=(on or date.today()).isoformat(),
                decision_note=note)
    return item


def campaign_status(data: dict, name: str, as_of: date | None = None) -> dict:
    camp = _find_campaign(data, name)
    items = camp["items"]
    counts = {d: sum(1 for i in items if i["decision"] == d)
              for d in ("pending", "approved", "revoke")}
    decided = counts["approved"] + counts["revoke"]
    due = parse_date(camp.get("due"))
    today = as_of or date.today()
    return {
        "campaign": camp["name"], "scope": camp["scope"],
        "created": camp["created"], "due": camp["due"],
        "overdue": bool(due and due < today and counts["pending"]),
        "total_items": len(items), **counts,
        "completion_pct": round(100.0 * decided / len(items), 2)
                          if items else None,
        "pending_accounts": [i["account"] for i in items
                             if i["decision"] == "pending"],
        "revoke_list": [{"account": i["account"], "system": i["system"],
                         "decided_by": i["decided_by"],
                         "decided_on": i["decided_on"]}
                        for i in items if i["decision"] == "revoke"],
        "note": camp["note"],
    }
