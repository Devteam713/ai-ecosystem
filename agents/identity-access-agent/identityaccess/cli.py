"""CLI: python3 -m identityaccess <command> ...
JSON on stdout except `report` (Markdown by default). Exit codes:
0 ok (unavailable checks reported in-band), 2 usage/input error --
including secret-shaped input, refused without echoing the value."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .audit import (dormant_accounts, mfa_coverage, orphaned_shared,
                    privileged_review)
from .ingest import IngestError, load_dataset, parse_date
from .register import (RegisterError, add_account, campaign_status,
                       create_campaign, decide, list_accounts,
                       load_register, remove_account, save_register)
from .report import audit_all, render_markdown
from .secrets_guard import SecretRefused

EXAMPLES = Path(__file__).resolve().parent.parent / "examples"
DEMO_AS_OF = "2026-12-24"


def _demo() -> dict:
    ds = load_dataset(EXAMPLES / "synthetic_accounts.csv")
    report = audit_all(ds, parse_date(DEMO_AS_OF))
    return {"demo": True,
            "data_label": "SYNTHETIC SAMPLE DATA - generated example, not "
                          "real accounts",
            "file": "examples/synthetic_accounts.csv",
            "as_of": DEMO_AS_OF, **report}


def _add_file_args(sp):
    sp.add_argument("file", help="CSV or JSON account export (references "
                                 "only; secret values are refused)")
    sp.add_argument("--map", default=None,
                    help="explicit mapping, e.g. mfa_enabled=has_2fa")
    sp.add_argument("--as-of", default=None,
                    help="YYYY-MM-DD reference date (default today)")
    return sp


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(
        prog="identityaccess",
        description="Defensive identity & access audits over supplied "
                    "account references. Secrets are refused, never echoed.")
    sub = p.add_subparsers(dest="cmd", required=True)

    sub.add_parser("demo", help="run on labeled synthetic example data")
    _add_file_args(sub.add_parser("audit", help="full audit, JSON"))
    _add_file_args(sub.add_parser("mfa", help="MFA coverage audit"))
    sp = _add_file_args(sub.add_parser("dormant", help="dormant accounts"))
    sp.add_argument("--days", type=int, default=90)
    sp = _add_file_args(sub.add_parser("privileged",
                                       help="privileged review cycle"))
    sp.add_argument("--interval-days", type=int, default=90)
    _add_file_args(sub.add_parser("orphans",
                                  help="orphaned/shared account flags"))
    sp = _add_file_args(sub.add_parser("report", help="Markdown/JSON report"))
    sp.add_argument("--format", choices=["markdown", "json"],
                    default="markdown")
    sp.add_argument("--out", default=None)

    reg = sub.add_parser("register", help="persistent account register")
    reg_sub = reg.add_subparsers(dest="reg_cmd", required=True)
    sp = reg_sub.add_parser("add", help="add an account reference")
    sp.add_argument("--register", required=True, help="register JSON path")
    for flag in ("account-id", "username", "system", "owner",
                 "owner-status", "account-type", "mfa-method",
                 "last-login", "created-at", "status", "reviewer",
                 "last-review", "notes"):
        sp.add_argument(f"--{flag}", default=None)
    for flag in ("privileged", "shared", "mfa-enabled"):
        sp.add_argument(f"--{flag}", default=None,
                        help="true/false (omit = unknown)")
    sp = reg_sub.add_parser("list", help="list register accounts")
    sp.add_argument("--register", required=True)
    sp.add_argument("--system", default=None)
    sp.add_argument("--privileged-only", action="store_true")
    sp = reg_sub.add_parser("remove", help="remove an account reference")
    sp.add_argument("--register", required=True)
    sp.add_argument("--account", required=True)
    sp.add_argument("--system", required=True)

    camp = sub.add_parser("campaign",
                          help="recertification campaigns (tracking only)")
    camp_sub = camp.add_subparsers(dest="camp_cmd", required=True)
    sp = camp_sub.add_parser("create")
    sp.add_argument("--register", required=True)
    sp.add_argument("--name", required=True)
    sp.add_argument("--scope", default="all",
                    help="all | privileged | system:<name>")
    sp.add_argument("--due", default=None, help="YYYY-MM-DD")
    sp = camp_sub.add_parser("decide",
                             help="record approve/revoke decision")
    sp.add_argument("--register", required=True)
    sp.add_argument("--campaign", required=True)
    sp.add_argument("--account", required=True)
    sp.add_argument("--system", default=None)
    sp.add_argument("--decision", required=True,
                    choices=["approve", "revoke"])
    sp.add_argument("--by", required=True, help="reviewer reference")
    sp.add_argument("--note", default=None)
    sp = camp_sub.add_parser("status")
    sp.add_argument("--register", required=True)
    sp.add_argument("--campaign", required=True)
    sp.add_argument("--as-of", default=None)

    args = p.parse_args(argv)
    try:
        if args.cmd == "demo":
            out = _demo()
        elif args.cmd == "register":
            data = load_register(args.register)
            if args.reg_cmd == "add":
                fields = {k.replace("-", "_"): getattr(args, k.replace("-", "_"))
                          for k in ("account_id", "username", "system",
                                    "owner", "owner_status", "account_type",
                                    "mfa_method", "last_login", "created_at",
                                    "status", "reviewer", "last_review",
                                    "notes", "privileged", "shared",
                                    "mfa_enabled")}
                out = {"added": add_account(data, fields)}
                save_register(args.register, data)
            elif args.reg_cmd == "list":
                rows = list_accounts(data, args.system,
                                     args.privileged_only)
                out = {"register": args.register, "count": len(rows),
                       "accounts": rows}
            else:
                out = {"removed": remove_account(data, args.account,
                                                 args.system)}
                save_register(args.register, data)
        elif args.cmd == "campaign":
            data = load_register(args.register)
            if args.camp_cmd == "create":
                camp_obj = create_campaign(data, args.name, args.scope,
                                           due=args.due)
                save_register(args.register, data)
                out = {"created": camp_obj["name"],
                       "items": len(camp_obj["items"]),
                       "due": camp_obj["due"], "note": camp_obj["note"]}
            elif args.camp_cmd == "decide":
                item = decide(data, args.campaign, args.account,
                              args.decision, args.by, system=args.system,
                              note=args.note)
                save_register(args.register, data)
                out = {"recorded": item,
                       "note": "tracking only; execute in the real system"}
            else:
                out = campaign_status(
                    data, args.campaign,
                    as_of=parse_date(args.as_of) if args.as_of else None)
        else:
            ds = load_dataset(args.file, map_override=args.map)
            as_of = parse_date(args.as_of) if args.as_of else None
            if args.as_of and as_of is None:
                raise IngestError("--as-of is not a parseable date")
            from datetime import date
            as_of = as_of or date.today()
            if args.cmd == "audit":
                out = audit_all(ds, as_of)
            elif args.cmd == "mfa":
                out = {"coverage": ds.coverage(), "mfa_coverage":
                       mfa_coverage(ds)}
            elif args.cmd == "dormant":
                out = {"coverage": ds.coverage(), "dormant":
                       dormant_accounts(ds, as_of, args.days)}
            elif args.cmd == "privileged":
                out = {"coverage": ds.coverage(), "privileged_review":
                       privileged_review(ds, as_of, args.interval_days)}
            elif args.cmd == "orphans":
                out = {"coverage": ds.coverage(), "orphaned_shared":
                       orphaned_shared(ds)}
            elif args.cmd == "report":
                report = audit_all(ds, as_of)
                text = (json.dumps(report, indent=2, default=str)
                        if args.format == "json"
                        else render_markdown(report))
                if args.out:
                    Path(args.out).write_text(text, encoding="utf-8")
                    print(json.dumps({"written": args.out,
                                      "format": args.format}))
                else:
                    print(text)
                return 0
        print(json.dumps(out, indent=2, default=str))
        return 0
    except (IngestError, RegisterError, SecretRefused, ValueError,
            OSError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
