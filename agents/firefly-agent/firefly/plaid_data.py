"""Plaid data layer for Firefly. Read-only; fail-closed; coverage tracked.

Calls the Muse Plaid connector CLI (/opt/hatch/bin/plaid). Balances are
last-reported, not live. Partial coverage is flagged, never hidden.
Account/credential IDs are used only for matching, never rendered.
"""
from __future__ import annotations

import json
import subprocess
from dataclasses import dataclass, field
from datetime import date, timedelta

PLAID_BIN = "/opt/hatch/bin/plaid"


class PlaidError(Exception):
    pass


def default_runner(args: list[str]) -> dict:
    """Run the plaid CLI and return parsed JSON. Raises PlaidError on failure."""
    try:
        proc = subprocess.run([PLAID_BIN, *args], capture_output=True,
                              text=True, timeout=120)
    except (OSError, subprocess.TimeoutExpired) as e:
        raise PlaidError(f"plaid {' '.join(args[:1])} could not run: {e}") from e
    try:
        data = json.loads(proc.stdout)
    except (json.JSONDecodeError, ValueError) as e:
        raise PlaidError(f"plaid {args[0]} returned non-JSON output") from e
    if not isinstance(data, dict):
        raise PlaidError(f"plaid {args[0]} returned unexpected shape")
    return data


@dataclass
class Coverage:
    institutions_ok: list[str] = field(default_factory=list)
    institutions_missing: list[str] = field(default_factory=list)
    partial: bool = False
    gaps: list[str] = field(default_factory=list)

    def note(self, gap: str) -> None:
        if gap not in self.gaps:
            self.gaps.append(gap)
        self.partial = True


@dataclass
class Snapshot:
    accounts: list[dict]
    transactions: list[dict]
    inflow_streams: list[dict]
    outflow_streams: list[dict]
    liabilities: dict
    holdings: list[dict]
    securities: list[dict]
    coverage: Coverage
    start_date: str
    end_date: str
    retrieved_at: str | None = None


def _institutions(body: dict, coverage: Coverage) -> None:
    for inst in body.get("institutions") or []:
        name = inst.get("display_name") or (inst.get("item") or {}).get("institution_name") or "institution"
        if inst.get("ok") is False or inst.get("read_state") not in (None, "succeeded"):
            if name not in coverage.institutions_missing:
                coverage.institutions_missing.append(name)
            coverage.note(f"{name} read did not fully succeed")
        elif name not in coverage.institutions_ok:
            coverage.institutions_ok.append(name)
    if body.get("partial"):
        coverage.note("connector reported partial coverage")


def fetch_snapshot(runner=default_runner, days: int = 90,
                   today: date | None = None) -> Snapshot:
    """Fetch every read Firefly needs. Core accounts read failing = raise."""
    today = today or date.today()
    start = (today - timedelta(days=max(1, days) - 1)).isoformat()
    end = today.isoformat()
    coverage = Coverage()

    acc = runner(["accounts"])
    if acc.get("ok") is False and not (acc.get("body") or {}).get("accounts"):
        raise PlaidError("accounts read failed; refusing to report figures")
    body = acc.get("body") or {}
    _institutions(body, coverage)
    accounts = body.get("accounts") or []
    retrieved_at = acc.get("retrieved_at")

    def optional(args: list[str], label: str) -> dict:
        try:
            data = runner(args)
        except PlaidError:
            coverage.note(f"{label} unavailable")
            return {}
        b = data.get("body") or {}
        _institutions(b, coverage)
        if data.get("ok") is False:
            coverage.note(f"{label} read reported failure; figures may be partial")
        return b

    tx_body = optional(["transactions-get", "--start-date", start,
                        "--end-date", end], "transactions")
    rec_body = optional(["transactions-recurring"], "recurring")
    liab_body = optional(["liabilities"], "liabilities")

    holdings: list[dict] = []
    securities: list[dict] = []
    if any(a.get("type") == "investment" for a in accounts):
        inv = optional(["investments-holdings"], "investments")
        holdings = inv.get("holdings") or []
        securities = inv.get("securities") or []
    else:
        coverage.note("no investment/brokerage account linked; holdings not covered")

    return Snapshot(
        accounts=accounts,
        transactions=tx_body.get("transactions") or [],
        inflow_streams=rec_body.get("inflow_streams") or [],
        outflow_streams=rec_body.get("outflow_streams") or [],
        liabilities=liab_body.get("liabilities") or {},
        holdings=holdings, securities=securities, coverage=coverage,
        start_date=start, end_date=end, retrieved_at=retrieved_at,
    )
