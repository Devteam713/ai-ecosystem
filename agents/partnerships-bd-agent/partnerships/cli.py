"""CLI: python3 -m partnerships <command> [file]. JSON stdout; exit 0 ok, 2 error."""
from __future__ import annotations
import argparse, json
from pathlib import Path
from . import core as _c
EXAMPLES = Path(__file__).resolve().parent.parent / "examples"
def main(argv=None):
    p=argparse.ArgumentParser(prog="partnerships"); sub=p.add_subparsers(dest="cmd",required=True)
    sub.add_parser("demo")
    for name in ("partners","pipeline","referrals","comarketing","renewals","scorecard"):
        sp=sub.add_parser(name); sp.add_argument("file")
        sp.add_argument("--as-of",default=None); sp.add_argument("--within-days",type=int,default=90)
        sp.add_argument("--type",default=None); sp.add_argument("--status",default=None)
        sp.add_argument("--tier",default=None); sp.add_argument("--text",default=None)
        sp.add_argument("--partner",default=None)
    args=p.parse_args(argv)
    try:
        if args.cmd=="demo":
            b=_c.load_book(EXAMPLES/"synthetic_partners.json"); ao="2026-01-01"
            out={"demo":True,"data_label":"SYNTHETIC SAMPLE DATA - invented partners/deals, not real agreements","as_of":ao,
                 "partners":_c.partner_register(b["partners"]),"pipeline":_c.pipeline(b["deals"]),
                 "referrals":_c.referrals_summary(b["referrals"]),
                 "comarketing":_c.comarketing_tasks(b["comarketing"],ao),
                 "renewals":_c.agreement_alerts(b["partners"],90,ao),
                 "scorecards":[_c.partner_scorecard(x,b["deals"],b["referrals"],b["comarketing"]) for x in b["partners"]]}
        else:
            b=_c.load_book(args.file)
            out={"partners":lambda:_c.partner_register(b["partners"],args.type,args.status,args.tier,args.text),
                 "pipeline":lambda:_c.pipeline(b["deals"]),
                 "referrals":lambda:_c.referrals_summary(b["referrals"]),
                 "comarketing":lambda:_c.comarketing_tasks(b["comarketing"],args.as_of,args.within_days),
                 "renewals":lambda:_c.agreement_alerts(b["partners"],args.within_days,args.as_of),
                 "scorecard":lambda:[_c.partner_scorecard(x,b["deals"],b["referrals"],b["comarketing"]) for x in b["partners"] if not args.partner or x.get("name")==args.partner]}[args.cmd]()
    except Exception as e:
        print(json.dumps({"error":str(e)})); return 2
    print(json.dumps(out,indent=2)); return 0
if __name__=="__main__": raise SystemExit(main())
