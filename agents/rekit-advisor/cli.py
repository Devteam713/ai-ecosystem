"""Rekit Advisor CLI. Read-only finance; profile writes are local JSON."""
from __future__ import annotations
import argparse, json
from .store import Store
from .core import live_brief, rekit_paper_status
from .tools import goals_status, debt_status, advisor_alerts

def main(argv=None) -> int:
    p = argparse.ArgumentParser(prog="rekit-advisor")
    sub = p.add_subparsers(dest="cmd", required=True)
    b = sub.add_parser("brief"); b.add_argument("--days", type=int, default=90)
    g = sub.add_parser("goal-add"); g.add_argument("name")
    g.add_argument("--target", type=float); g.add_argument("--date")
    g.add_argument("--saved", type=float, default=0); g.add_argument("--note", default="")
    sub.add_parser("goals")
    n = sub.add_parser("note-add"); n.add_argument("text")
    sub.add_parser("notes")
    a = sub.add_parser("asset-add"); a.add_argument("name"); a.add_argument("kind")
    a.add_argument("value", type=float); a.add_argument("--valued-on")
    a.add_argument("--source", default=""); a.add_argument("--address")
    d = sub.add_parser("debt-add"); d.add_argument("name"); d.add_argument("balance", type=float)
    d.add_argument("--apr", type=float); d.add_argument("--minimum", type=float)
    d.add_argument("--due-day", type=int)
    sub.add_parser("debts"); sub.add_parser("alerts"); sub.add_parser("rekit-status")
    v = sub.add_parser("vault-add"); v.add_argument("name"); v.add_argument("type"); v.add_argument("path")
    vs = sub.add_parser("vault"); vs.add_argument("query", nargs="?", default="")
    args = p.parse_args(argv)
    store = Store()
    if args.cmd == "brief":
        print(live_brief(store.data, days=args.days))
    elif args.cmd == "goal-add":
        print(json.dumps(store.add_goal(args.name, args.target, args.date,
                                        saved_amount=args.saved, note=args.note), indent=2))
    elif args.cmd == "goals":
        print(json.dumps(goals_status(), indent=2, default=str))
    elif args.cmd == "note-add":
        print(json.dumps(store.add_note(args.text)))
    elif args.cmd == "notes":
        print(json.dumps(store.data["notes"], indent=2))
    elif args.cmd == "asset-add":
        print(json.dumps(store.add_asset(args.name, args.kind, args.value,
                                         args.valued_on, args.source, args.address), indent=2))
    elif args.cmd == "debt-add":
        print(json.dumps(store.add_debt(args.name, args.balance, args.apr,
                                        args.minimum, args.due_day), indent=2))
    elif args.cmd == "debts":
        print(json.dumps(debt_status(), indent=2, default=str))
    elif args.cmd == "alerts":
        print(json.dumps(advisor_alerts(), indent=2, default=str))
    elif args.cmd == "rekit-status":
        print(json.dumps(rekit_paper_status(), indent=2))
    elif args.cmd == "vault-add":
        print(json.dumps(store.add_vault_doc(args.name, args.type, args.path), indent=2))
    elif args.cmd == "vault":
        q = args.query.lower()
        print(json.dumps([x for x in store.data["vault"]
                          if q in (x["name"] + x["type"]).lower()], indent=2))
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
