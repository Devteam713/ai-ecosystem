"""CLI: python3 -m realestate <command> ...  JSON on stdout.
Exit 0 ok (unavailable reported in-band), 2 usage/input error."""
from __future__ import annotations
import argparse, json, sys
from pathlib import Path
from .compare import investment_metrics, rent_vs_buy, savings_plan, score_properties
from .mortgage import amortisation_schedule
EXAMPLES = Path(__file__).resolve().parent.parent / "examples"

def _demo() -> dict:
    data = json.loads((EXAMPLES/"synthetic_properties.json").read_text())
    m = amortisation_schedule(240000, 6.5, 30, schedule_limit=3)
    return {"demo": True,
      "data_label": "SYNTHETIC SAMPLE DATA - generic example figures, not a real listing",
      "house_goal_context": "generic down-payment/house planning example; no invented listings",
      "mortgage_240k_6.5pct_30y": {k: m[k] for k in
        ("monthly_payment","total_interest","total_paid","payoff_months")},
      "rent_vs_buy": rent_vs_buy(300000, 60000, 6.5, 30, 7, 1800,
        rent_growth_pct=3, appreciation_pct=3, property_tax_pct=1.1,
        insurance_annual=1800, maintenance_pct=1, closing_cost_pct=2,
        selling_cost_pct=6),
      "investment_example": investment_metrics(200000, 1500, vacancy_pct=5,
        annual_expenses=6000, down_payment=40000, annual_rate_pct=0,
        mortgage_years=20),
      "down_payment_plan": savings_plan(60000, saved=10000,
        monthly_contribution=1000, start_date="2026-01-01"),
      "property_scores": score_properties(data["properties"], data["weights"])}

def main(argv=None) -> int:
    p = argparse.ArgumentParser(prog="realestate",
        description="Mortgage / rent-vs-buy / returns / savings / scoring (planning only).")
    sub = p.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("mortgage"); s.add_argument("--principal", type=float, required=True)
    s.add_argument("--rate", type=float, required=True); s.add_argument("--years", type=float, required=True)
    s.add_argument("--extra", type=float, default=0.0); s.add_argument("--schedule-limit", type=int, default=12)
    s = sub.add_parser("rent-vs-buy")
    for n, t, d in [("price",float,None),("down",float,None),("rate",float,None),
      ("mortgage-years",float,30),("horizon-years",float,None),("rent",float,None),
      ("rent-growth",float,0),("appreciation",float,0),("property-tax",float,0),
      ("insurance-annual",float,0),("maintenance",float,0),("closing-cost",float,0),
      ("selling-cost",float,0)]:
        s.add_argument(f"--{n}", type=t, default=d, required=d is None)
    s = sub.add_parser("investment"); s.add_argument("--price", type=float, required=True)
    s.add_argument("--rent", type=float, required=True); s.add_argument("--vacancy", type=float, default=0)
    s.add_argument("--expenses", type=float, default=0); s.add_argument("--down", type=float)
    s.add_argument("--rate", type=float); s.add_argument("--years", type=float)
    s.add_argument("--closing-costs", type=float, default=0)
    s = sub.add_parser("savings"); s.add_argument("--target", type=float, required=True)
    s.add_argument("--saved", type=float, default=0); s.add_argument("--monthly", type=float)
    s.add_argument("--months", type=int); s.add_argument("--return-pct", type=float, default=0)
    s.add_argument("--start-date")
    s = sub.add_parser("score"); s.add_argument("file", help="JSON {weights, properties}")
    sub.add_parser("demo")
    a = p.parse_args(argv)
    try:
        if a.cmd == "demo": out = _demo()
        elif a.cmd == "mortgage":
            out = amortisation_schedule(a.principal, a.rate, a.years,
                    extra_monthly=a.extra, schedule_limit=a.schedule_limit)
        elif a.cmd == "rent-vs-buy":
            out = rent_vs_buy(a.price, a.down, a.rate, a.mortgage_years,
                a.horizon_years, a.rent, rent_growth_pct=a.rent_growth,
                appreciation_pct=a.appreciation, property_tax_pct=a.property_tax,
                insurance_annual=a.insurance_annual, maintenance_pct=a.maintenance,
                closing_cost_pct=a.closing_cost, selling_cost_pct=a.selling_cost)
        elif a.cmd == "investment":
            out = investment_metrics(a.price, a.rent, vacancy_pct=a.vacancy,
                annual_expenses=a.expenses, down_payment=a.down,
                annual_rate_pct=a.rate, mortgage_years=a.years,
                closing_costs=a.closing_costs)
        elif a.cmd == "savings":
            out = savings_plan(a.target, saved=a.saved,
                monthly_contribution=a.monthly, months=a.months,
                annual_return_pct=a.return_pct, start_date=a.start_date)
        elif a.cmd == "score":
            data = json.loads(Path(a.file).read_text())
            out = score_properties(data["properties"], data["weights"])
            if data.get("_label"): out["data_label"] = data["_label"]
        print(json.dumps(out, indent=2, default=str)); return 0
    except (ValueError, OSError, KeyError, json.JSONDecodeError) as e:
        print(f"error: {e}", file=sys.stderr); return 2
if __name__ == "__main__": raise SystemExit(main())
