"""CLI: python3 -m procurement <command>. JSON stdout. Exit 0 ok, 2 usage/input error.
No command buys or pays; approve/reject only record a named human decision."""
from __future__ import annotations
import argparse, json, sys
from pathlib import Path
from .quotes import compare_quotes
from .requests import add_request, transition
from .store import ProcurementError, load_json, load_store, save_store
from .vendors import add_contract, add_vendor, renewal_alerts, spend_by_category
EXAMPLES = Path(__file__).resolve().parent.parent / "examples"
def _demo():
    store = load_store(EXAMPLES / "synthetic_procurement_store.json")
    quotes = load_json(EXAMPLES / "synthetic_quotes.json")
    return {"demo": True, "data_label": "SYNTHETIC SAMPLE DATA - generated example, not Erik's or any real company's records",
      "vendors": store["vendors"], "spend": spend_by_category(store["contracts"]),
      "renewals_within_90d_as_of_2026-12-24": renewal_alerts(store["contracts"], 90, "2026-12-24"),
      "quote_comparison": compare_quotes(quotes["quotes"], quotes.get("weights")),
      "requests": store["requests"],
      "gate": "approval records a human decision only - no auto-buy, payment or order exists in this agent"}
def main(argv=None):
    p = argparse.ArgumentParser(prog="procurement", description="Procurement/vendor tracking over data you supply. No auto-buy.")
    sub = p.add_subparsers(dest="cmd", required=True)
    sp = sub.add_parser("add-vendor"); sp.add_argument("--store", required=True); sp.add_argument("--name", required=True)
    sp.add_argument("--category", default="unavailable"); sp.add_argument("--contact", default="unavailable")
    sp = sub.add_parser("list-vendors"); sp.add_argument("--store", required=True)
    sp = sub.add_parser("add-contract"); sp.add_argument("--store", required=True); sp.add_argument("--vendor", required=True)
    sp.add_argument("--annual-spend", type=float, required=True); sp.add_argument("--category", default="unavailable")
    sp.add_argument("--renewal-date", default=None); sp.add_argument("--terms", default="unavailable")
    sp = sub.add_parser("renewals"); sp.add_argument("--store", required=True)
    sp.add_argument("--within-days", type=int, default=90); sp.add_argument("--as-of", default=None)
    sp = sub.add_parser("spend"); sp.add_argument("--store", required=True)
    sp = sub.add_parser("compare-quotes"); sp.add_argument("file")
    sp = sub.add_parser("add-request"); sp.add_argument("--store", required=True); sp.add_argument("--id", required=True)
    sp.add_argument("--item", required=True); sp.add_argument("--vendor", default="unavailable")
    sp.add_argument("--estimated-cost", type=float, default=None); sp.add_argument("--justification", default="unavailable")
    for name in ("submit-request", "approve-request", "reject-request"):
        sp = sub.add_parser(name); sp.add_argument("--store", required=True); sp.add_argument("--id", required=True)
        if name != "submit-request": sp.add_argument("--approver", required=True, help="named human deciding")
    sp = sub.add_parser("list-requests"); sp.add_argument("--store", required=True)
    sub.add_parser("demo", help="run on labeled synthetic example data")
    args = p.parse_args(argv)
    try:
        if args.cmd == "demo": out = _demo()
        elif args.cmd == "compare-quotes":
            data = load_json(args.file)
            out = compare_quotes(data.get("quotes", []) if isinstance(data, dict) else data,
                                 data.get("weights") if isinstance(data, dict) else None)
        else:
            store = load_store(args.store)
            if args.cmd == "add-vendor": out = add_vendor(store, vars(args)); save_store(args.store, store)
            elif args.cmd == "list-vendors": out = {"vendors": store["vendors"]}
            elif args.cmd == "add-contract":
                out = add_contract(store, {"vendor": args.vendor, "annual_spend": args.annual_spend, "category": args.category, "renewal_date": args.renewal_date, "terms": args.terms}); save_store(args.store, store)
            elif args.cmd == "renewals": out = renewal_alerts(store["contracts"], args.within_days, args.as_of)
            elif args.cmd == "spend": out = spend_by_category(store["contracts"])
            elif args.cmd == "add-request":
                out = add_request(store, {"id": args.id, "item": args.item, "vendor": args.vendor, "estimated_cost": args.estimated_cost, "justification": args.justification}); save_store(args.store, store)
            elif args.cmd == "list-requests": out = {"requests": store["requests"]}
            else:
                target = {"submit-request": "pending", "approve-request": "approved", "reject-request": "rejected"}[args.cmd]
                out = transition(store, args.id, target, getattr(args, "approver", None)); save_store(args.store, store)
        print(json.dumps(out, indent=2, default=str)); return 0
    except (ProcurementError, ValueError) as e:
        print(f"error: {e}", file=sys.stderr); return 2
