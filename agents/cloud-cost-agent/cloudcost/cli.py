"""CLI: python3 -m cloudcost <demo|analyze|waste|variance>
JSON on stdout. Exit 0 ok (alerts/flags reported, not errors), 2 input error.
No cloud/billing API calls; supplied CSV only."""
from __future__ import annotations
import argparse, json, sys
from pathlib import Path
from .core import CostError, analyze, load_billing_csv, month_over_month, waste_flags
from .secrets_guard import SecretRefused
EXAMPLES = Path(__file__).resolve().parent.parent / "examples"

def _budgets(spec):
    out = {}
    for part in (spec or "").split(","):
        if not part.strip(): continue
        if ":" not in part: raise CostError("budget format: service:amount[,total:amount]")
        k, v = part.rsplit(":", 1); out[k.strip()] = float(v)
    return out

def main(argv=None) -> int:
    p = argparse.ArgumentParser(prog="cloudcost", description="Supplied billing CSV analysis. No cloud APIs, no infra changes.")
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("demo", help="labeled synthetic sample")
    for name, help_ in (("analyze", "full analysis"), ("waste", "waste heuristics"), ("variance", "month-over-month")):
        sp = sub.add_parser(name, help=help_); sp.add_argument("csv")
        if name == "analyze":
            sp.add_argument("--budget", default=None, help="e.g. compute:500,total:1000")
            sp.add_argument("--units", type=float, default=None)
            sp.add_argument("--unit-name", default="unit")
    a = p.parse_args(argv)
    try:
        if a.cmd == "demo":
            rows = load_billing_csv(EXAMPLES / "synthetic_billing.csv")
            out = {"demo": True, "data_label": "SYNTHETIC SAMPLE DATA - generated billing CSV, not Erik's or any real account's records",
                   **analyze(rows, budgets={"compute": 500, "total": 1000}, units=2500, unit_name="order")}
        elif a.cmd == "analyze":
            out = analyze(load_billing_csv(a.csv), budgets=_budgets(a.budget), units=a.units, unit_name=a.unit_name)
        elif a.cmd == "waste":
            out = waste_flags(load_billing_csv(a.csv))
        else:
            out = month_over_month(load_billing_csv(a.csv))
    except (CostError, SecretRefused, ValueError) as e:
        print(f"error: {e}", file=sys.stderr); return 2
    print(json.dumps(out, indent=2)); return 0
