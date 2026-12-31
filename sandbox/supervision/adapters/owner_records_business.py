#!/usr/bin/env python3
"""Owner-records adapter, subset B (business/ops supplied agents).

Populates each agent CLI from Erik's REAL records only: MEMORY.md +
memory/topics + memory/people counts/anchors, agent-sandbox/fleet-live.json,
Printify local shop file, Agency 0/0, Pi Next deadlines, Altima record,
BCBSTX renewed coverage, solo-operator honest zeros, and Stripe/Plaid/
Printify connector *status counts* (no balances, ids, or account data).

Every derived record is anchor-checked against its source file at run
time: if the anchor text is gone, the agent reports ok=False instead of
emitting a stale record. Truly missing records -> ok=False with the exact
record needed. Summaries are counts only (numeric values); no PII, money
amounts, secrets, sends, or posts. Inputs live in a temp dir, deleted
after the run. Does not touch live.py/feed and pushes nothing.

run() -> list[{agent, ok, source, summary, error}]
"""
from __future__ import annotations

import csv
import datetime
import io
import json
import os
import subprocess
import tempfile

WS = os.path.expanduser("~/workspace")
HOME = os.path.expanduser("~")
TODAY = datetime.date.today()
AS_OF = TODAY.isoformat()
BIN = "/opt/hatch/bin"


class Missing(Exception):
    pass


def read(path):
    with open(os.path.join(HOME, path), encoding="utf-8", errors="replace") as f:
        return f.read()


def anchor(text, *needles, what="record"):
    for n in needles:
        if n not in text:
            raise Missing(f"source anchor missing for {what}: {n!r} "
                          "(record no longer in memory; re-supply it)")


def fleet():
    with open(os.path.join(WS, "agent-sandbox/fleet-live.json")) as f:
        return json.load(f)


def connector_counts():
    """Status counts only; fail-soft, never ids/balances."""
    out = {}
    for name, cmd, key in (
        ("stripe", [f"{BIN}/stripe", "status"], None),
        ("plaid", [f"{BIN}/plaid", "status"], "linked_institutions"),
        ("printify", [f"{BIN}/printify", "status"], None),
    ):
        try:
            p = subprocess.run(cmd, capture_output=True, text=True, timeout=25)
            data = json.loads(p.stdout) if p.returncode == 0 else {}
        except Exception:
            data = {}
        if data.get("ok") or data.get("connected") or data.get("authenticated"):
            out[f"{name}_connected"] = 1
            if key and isinstance(data.get(key), int):
                out[f"{name}_{key}"] = data[key]
            if name == "stripe" and isinstance(data.get("available_tools"), list):
                out["stripe_tools"] = len(data["available_tools"])
    return out


class Runner:
    def __init__(self, tmp):
        self.tmp = tmp

    def write(self, name, obj):
        path = os.path.join(self.tmp, name)
        with open(path, "w") as f:
            f.write(obj if isinstance(obj, str) else json.dumps(obj))
        return path

    def cli(self, agent, *args):
        p = subprocess.run(["python3", *args], cwd=os.path.join(WS, agent),
                           capture_output=True, text=True, timeout=60)
        if p.returncode != 0:
            raise Missing(f"CLI exit {p.returncode}: {p.stderr.strip()[-200:]}")
        try:
            return json.loads(p.stdout)
        except Exception:
            return {}


def ok(agent, source, summary):
    assert all(isinstance(v, (int, float)) and not isinstance(v, bool)
               for v in summary.values()), f"{agent} summary not counts-only"
    return {"agent": agent, "ok": True, "source": source,
            "summary": summary, "error": None}


def not_ok(agent, source, error):
    return {"agent": agent, "ok": False, "source": source,
            "summary": {"records_supplied": 0}, "error": error}


def run():
    memory = read("MEMORY.md")
    agents_md = read("AGENTS.md")
    fl = fleet()
    totals, depts = fl["totals"], fl["departments"]
    live_counts = (fl.get("live_connectors") or {}).get("counts", {})
    blockers = (fl.get("live_connectors") or {}).get("blockers", [])
    conn = connector_counts()
    results = []

    with tempfile.TemporaryDirectory(prefix="owner-records-business-") as tmp:
        r = Runner(tmp)

        def attempt(agent, source, fn):
            try:
                results.append(ok(agent, source, fn()))
            except Missing as e:
                results.append(not_ok(agent, source, str(e)))
            except Exception as e:  # fail closed, never invented
                results.append(not_ok(agent, source,
                                      f"{type(e).__name__}: {e}"))

        # 1 advertising-paid-media: ad packs built, nothing posted -> 0 campaigns
        def advertising():
            anchor(memory, "ad packs built, nothing posted", what="ad packs")
            p = r.write("ads.json", {"campaigns": []})
            out = r.cli("advertising-paid-media-agent", "-m",
                        "advertising_paid_media", "analyze", p, "--as-of", AS_OF)
            return {"campaigns": out.get("coverage", {}).get("rows_accepted", 0),
                    "ad_packs_posted": 0}
        attempt("advertising-paid-media-agent",
                "MEMORY.md: ad packs built, nothing posted (honest zero campaigns)",
                advertising)

        # 2 beta-program: Play closed test 0/12 testers
        def beta():
            anchor(memory, "Play closed test needs 12 tester emails",
                   what="closed-test tester requirement")
            store = {"waves": [{"id": "WAVE-1", "name": "Play closed test",
                                "capacity": 12, "status": "open"}],
                     "testers": [], "feedback": [],
                     "exit_criteria": [{"id": "EC-1",
                                        "name": "Tester emails collected",
                                        "target": 12, "current": 0,
                                        "comparator": ">=", "unit": "testers"}]}
            p = r.write("beta.json", store)
            out = r.cli("beta-program-agent", "-m", "betaprog", "list",
                        "--store", p)
            return {"waves": 1, "wave_capacity": 12,
                    "testers": out.get("roster", {}).get("testers", 0)}
        attempt("beta-program-agent",
                "MEMORY.md: Play closed test needs 12 tester emails (0/12)",
                beta)

        # 3 case-management: legal matter counts only, generic titles
        def cases():
            matters = [
                ("Legal matter 1", "UberEats conference attendance required"),
                ("Legal matter 2", "Route moving forward"),
                ("Legal matter 3", "Texas unclaimed packet needs"),
                ("Legal matter 4", "Credit Genie withdrawal confirmation awaited"),
                ("Legal matter 5", "Incognito discovery ahead"),
            ]
            rows = ["case_id,title,matter_type,status,opened_date,deadline,owner"]
            for i, (title, needle) in enumerate(matters, 1):
                anchor(memory, needle, what=title)
                rows.append(f"L{i},{title},legal,open,,,owner")
            p = r.write("cases.csv", "\n".join(rows) + "\n")
            out = r.cli("case-management-agent", "-m", "casemgmt", "cases", p,
                        "--today", AS_OF)
            return {"cases": out.get("coverage", {}).get("rows", len(matters)),
                    "open_cases": len(matters)}
        attempt("case-management-agent",
                "MEMORY.md legal line (counts only, generic titles, no amounts)",
                cases)

        # 4 enterprise-data: fleet-live departments as a registered dataset
        def enterprise():
            buf = io.StringIO()
            w = csv.writer(buf)
            w.writerow(["department", "agents", "pass", "fail", "not_applicable"])
            for d in depts:
                w.writerow([d["name"], d["agents"], d["pass"], d["fail"],
                            d["not_applicable"]])
            p = r.write("departments.csv", buf.getvalue())
            cat = os.path.join(tmp, "catalog.json")
            r.cli("enterprise-data-agent", "-m", "edata", "--catalog", cat,
                  "--actor", "owner", "register", "fleet_departments", p,
                  "--owner", "owner", "--tag", "fleet-live",
                  "--access", "internal")
            out = r.cli("enterprise-data-agent", "-m", "edata", "--catalog",
                        cat, "profile", "fleet_departments")
            return {"datasets": 1, "rows": out.get("row_count", len(depts)),
                    "columns": out.get("column_count", 5),
                    "agents": totals["agents"], "departments": len(depts)}
        attempt("enterprise-data-agent",
                "agent-sandbox/fleet-live.json departments/totals",
                enterprise)

        # 5 fleet-vehicle: the Altima record, nothing else supplied
        def vehicle():
            anchor(memory, "2008 Nissan Altima 3.5 SE", what="Altima record")
            p = r.write("fleet.json", {
                "as_of": AS_OF,
                "vehicles": [{"id": "altima-2008",
                              "name": "2008 Nissan Altima 3.5 SE",
                              "year": 2008, "make": "Nissan",
                              "model": "Altima 3.5 SE"}],
                "expenses": [], "fuel_log": [], "maintenance": [],
                "repairs": []})
            out = r.cli("fleet-vehicle-agent", "-m", "fleetvehicle",
                        "summary", p)
            cov = out.get("coverage", {})
            return {"vehicles": cov.get("vehicles", 1),
                    "fuel_entries": cov.get("fuel_entries", 0),
                    "maintenance_tasks": cov.get("maintenance_tasks", 0),
                    "repairs": cov.get("repairs", 0)}
        attempt("fleet-vehicle-agent",
                "MEMORY.md imported snapshot: 2008 Nissan Altima 3.5 SE "
                "(no odometer/fuel/maintenance supplied)", vehicle)

        # 6 fpna-budgeting: real Cloudflare quota budget vs actual + conn counts
        def fpna():
            anchor(memory, "154/100,000 daily requests",
                   what="Cloudflare quota usage")
            p = r.write("fpna.json", {"budget_lines": [{
                "id": "CF-QUOTA", "department": "operations",
                "category": "cloud-request-quota-daily",
                "line_type": "expense", "period": "2026-12",
                "budget": 100000, "actual": 154, "forecast": None}]})
            out = r.cli("fpna-budgeting-agent", "-m", "fpna_budgeting",
                        "analyze", p, "--as-of", AS_OF)
            s = {"budget_lines": out.get("coverage", {}).get("rows_accepted", 1),
                 "quota_budget": 100000, "quota_actual": 154}
            s.update(conn)
            return s
        attempt("fpna-budgeting-agent",
                "MEMORY.md Cloudflare Free headroom 154/100,000 (2026-12-30) "
                "+ Stripe/Plaid/Printify status counts; no money budget supplied",
                fpna)

        # 7 growth-experiments: no experiment rows exist; CLI rejects empty
        results.append(not_ok(
            "growth-experiments-agent",
            "MEMORY.md/topics searched: SEO/ad packs/Pi growth notes, "
            "no experiment metrics",
            "exact record needed: experiments.csv rows with id,name,status,"
            "control_visitors,control_conversions,variant_visitors,"
            "variant_conversions (header-only file is rejected by the CLI)"))

        # 8 human-resources: solo operator, honest zero employees
        def hr():
            p = r.write("hr.json", {"as_of": AS_OF, "employees": [],
                                    "pto_requests": [], "reviews": [],
                                    "training": [], "onboarding_tasks": [],
                                    "policies": [],
                                    "policy_acknowledgments": []})
            out = r.cli("human-resources-agent", "-m", "hragent", "analyze",
                        p, "--as-of", AS_OF)
            sec = out.get("coverage", {}).get("sections_present", {})
            return {"employees": sec.get("employees", 0),
                    "pto_requests": sec.get("pto_requests", 0),
                    "reviews": sec.get("reviews", 0)}
        attempt("human-resources-agent",
                "solo operator (owner only, no employees on record); "
                "honest zero accepted by CLI", hr)

        # 9 insurance: BCBSTX health renewed+paid; other types not on record
        def insurance():
            anchor(memory, "BCBSTX 2027 coverage is already renewed and paid",
                   what="BCBSTX renewal")
            p = r.write("insurance.json", {
                "checklist": ["auto", "home", "life", "health"],
                "policies": [{"type": "health", "provider": "BCBSTX",
                              "renewal_date": None}],
                "claims": []})
            reg = r.cli("insurance-agent", "-m", "insurance", "register", p)
            gaps = r.cli("insurance-agent", "-m", "insurance", "gaps", p,
                         "--checklist", "auto,home,life,health")
            return {"policies": reg.get("policy_count", 1),
                    "checklist_types": 4,
                    "types_present": len(gaps.get("present", [])),
                    "types_missing_from_register": len(gaps.get("missing", [])),
                    "claims": 0}
        attempt("insurance-agent",
                "MEMORY.md: BCBSTX 2027 renewed and paid (premium/dates "
                "not supplied; auto/home/life not on record)", insurance)

        # 10 internal-audit: fleet departments universe + live blockers
        def audit():
            p = r.write("audit.json", {
                "universe": [{"id": f"D{i+1}", "name": d["name"],
                              "owner": "owner"}
                             for i, d in enumerate(depts)],
                "plan": [],
                "findings": [{"id": f"F{i+1}",
                              "title": f"Connector blocker {i+1}",
                              "status": "open"}
                             for i in range(len(blockers))],
                "actions": [], "tests": [], "evidence": []})
            out = r.cli("internal-audit-agent", "-m", "internalaudit",
                        "universe", p)
            return {"audit_entities": out.get("entity_count", len(depts)),
                    "findings": len(blockers),
                    "agents": totals["agents"],
                    "live": live_counts.get("live", 0),
                    "gated": live_counts.get("gated", 0),
                    "supplied": live_counts.get("supplied", 0)}
        attempt("internal-audit-agent",
                "fleet-live.json departments + live_connectors blockers/counts",
                audit)

        # 11 inventory-warehouse: Printify local file, POD unpublished, qty 0
        def inventory():
            with open(os.path.join(WS, "gordons-shop-list.json")) as f:
                products = json.load(f)["body"]["data"]
            items = [{"sku": f"P{i+1}", "name": p_.get("title", f"Product {i+1}"),
                      "qty_on_hand": 0} for i, p_ in enumerate(products)]
            p = r.write("inventory.json",
                        {"items": items, "counts": [], "movements": []})
            out = r.cli("inventory-warehouse-agent", "-m", "inventory",
                        "stock", p)
            return {"skus_in_local_file": out.get("sku_count", len(items)),
                    "units_on_hand": int(out.get("total_units", 0)),
                    "movements": out.get("movement_count", 0)}
        attempt("inventory-warehouse-agent",
                "gordons-shop-list.json (local Printify export, 2026-11-05); "
                "print-on-demand + unpublished 2026-12-09, so on-hand is 0; "
                "memory records 18 unpublished vs 17 in this stale file",
                inventory)

        # 12 launch-manager: Pi Next, three apps, 2027-01-05 deadline
        def launch():
            anchor(memory, "Pi Next deadline 2027-01-05",
                   "Retro Pixel Fighter (listing in review, entry in)",
                   "Sentenial-X (pack staged Dec 27, nothing submitted",
                   "Grocery Merge (61s narrated demo exists",
                   what="Pi Next entries")
            store = {
                "launch": {"name": "Pi Next", "launch_date": "2027-01-05"},
                "checklist": [
                    {"id": "CHK-1", "title": "Retro Pixel Fighter listing review",
                     "category": "submission", "status": "in_progress",
                     "owner": "owner", "required": True, "due": "2027-01-05"},
                    {"id": "CHK-2", "title": "Sentenial-X entry completion",
                     "category": "submission", "status": "pending",
                     "owner": "owner", "required": True, "due": "2027-01-05"},
                    {"id": "CHK-3", "title": "Grocery Merge demo upload + entry",
                     "category": "submission", "status": "pending",
                     "owner": "owner", "required": True, "due": "2027-01-05"}],
                "milestones": [{"id": "M1", "title": "Pi Next deadline",
                                "date": "2027-01-05", "status": "pending",
                                "owner": "owner"}],
                "risks": [], "comms": [], "checklist_runs": [],
                "gate_decisions": []}
            p = r.write("launch.json", store)
            out = r.cli("launch-manager-agent", "-m", "launchmgr", "list",
                        "--store", p)
            chk = out.get("checklist", store["checklist"])
            return {"checklist_items": len(chk),
                    "pending": sum(1 for c in chk
                                   if c.get("status") == "pending"),
                    "in_progress": sum(1 for c in chk
                                       if c.get("status") == "in_progress"),
                    "milestones": len(out.get("milestones", []))}
        attempt("launch-manager-agent",
                "MEMORY.md Pi Next 2027-01-05: three app entries and states",
                launch)

        # 13 legal-compliance: dated obligations from memory, counts only
        def legal():
            obligations = [
                ("O1", "Pi Next deadline", "2027-01-05",
                 "Pi Next deadline 2027-01-05"),
                ("O2", "Replit personal projects deletion", "2027-01-15",
                 "Replit personal projects delete 2027-01-15"),
                ("O3", "Storage payment deadline", "2027-01-06",
                 "pay by 2027-01-06"),
                ("O4", "Database cluster auto-pause check", "2027-01-04",
                 "auto-pauses 2027-01-04"),
            ]
            obs = []
            for oid, title, due, needle in obligations:
                anchor(memory, needle, what=title)
                obs.append({"id": oid, "title": title, "due_date": due,
                            "owner": "owner", "status": "open"})
            p = r.write("legal.json", {"as_of": AS_OF, "contracts": [],
                                       "obligations": obs, "checklists": [],
                                       "documents": [], "risks": []})
            r.cli("legal-compliance-agent", "-m", "legalcompliance",
                  "analyze", p, "--as-of", AS_OF)
            return {"obligations": len(obs), "contracts_supplied": 0}
        attempt("legal-compliance-agent",
                "MEMORY.md dated obligations (counts/dates only, no amounts)",
                legal)

        # 14 logistics-fulfillment: store unpublished/offline -> 0 shipments
        def logistics():
            anchor(read("memory/people/printify.md"),
                   "all 18 products in shop", "were unpublished",
                   what="Printify takedown")
            p = r.write("logistics.json", {"shipments": []})
            out = r.cli("logistics-fulfillment-agent", "-m",
                        "logistics_fulfillment", "analyze", p,
                        "--as-of", AS_OF)
            return {"shipments": out.get("coverage", {}).get("rows_accepted", 0),
                    "products_unpublished": 18}
        attempt("logistics-fulfillment-agent",
                "memory/people/printify.md: all 18 products unpublished "
                "2026-12-09, store offline (scoped honest zero shipments)",
                logistics)

        # 15 operations-people: solo owner headcount + fleet departments
        def ops_people():
            p = r.write("headcount.csv",
                        "role,department,headcount,annual_salary,"
                        "benefits_load_pct,one_time_cost,start_month,status\n"
                        "Owner,Operations,1,,,,,active\n")
            out = r.cli("operations-people-agent", "-m", "opspeople",
                        "headcount", p)
            return {"headcount_rows": out.get("coverage", {}).get("rows", 1),
                    "people": 1, "fleet_departments": len(depts),
                    "fleet_agents": totals["agents"]}
        attempt("operations-people-agent",
                "solo operator headcount (salary not supplied) + "
                "fleet-live departments/agents as operated org", ops_people)

        # 16 partnerships-bd: platforms in use are vendors, not BD partners
        results.append(not_ok(
            "partnerships-bd-agent",
            "MEMORY.md/topics searched: platform/vendor relationships only, "
            "no partner agreements on record",
            "exact record needed: partners register rows with name,type,"
            "status,agreement_end (plus deals/referrals/comarketing if any); "
            "vendor platforms are recorded under procurement, not BD"))

        # 17 payroll: solo operator, honest zero employees
        def payroll():
            p = r.write("payroll.json", {"employees": []})
            out = r.cli("payroll-agent", "-m", "payroll", "summary", p)
            return {"employees": out.get("employee_count", 0)}
        attempt("payroll-agent",
                "solo operator (no payroll employees on record); "
                "honest zero accepted by CLI", payroll)

        # 18 procurement-vendor: real platforms in use + connector status
        def procurement():
            anchor(memory, "Live free on Cloudflare", what="Cloudflare use")
            vendors = [
                {"name": "Cloudflare", "category": "hosting", "status": "active"},
                {"name": "Vercel", "category": "hosting", "status": "active"},
                {"name": "Printify", "category": "print-on-demand",
                 "status": "active"},
                {"name": "Stripe", "category": "payments", "status": "active"},
                {"name": "Plaid", "category": "finance-data", "status": "active"},
                {"name": "GitHub", "category": "code-hosting",
                 "status": "active"},
            ]
            p = r.write("procurement.json",
                        {"vendors": vendors, "contracts": [], "requests": []})
            out = r.cli("procurement-vendor-agent", "-m", "procurement",
                        "list-vendors", "--store", p)
            s = {"vendors": len(out.get("vendors", vendors)),
                 "contracts_supplied": 0, "requests": 0}
            s.update({k: v for k, v in conn.items()
                      if k.endswith("_connected")})
            return s
        attempt("procurement-vendor-agent",
                "MEMORY.md platforms in use + Stripe/Plaid/Printify status "
                "counts (contract spend/renewals not supplied)", procurement)

        # 19 referral-affiliate: no program/referrals on record
        results.append(not_ok(
            "referral-affiliate-agent",
            "MEMORY.md/topics searched: no referral/affiliate program "
            "or referral rows on record",
            "exact record needed: program terms (commission_rate, "
            "min_payout, status) and referrals.csv rows with referral_id,"
            "referrer_id,referee_id,date,order_amount,status "
            "(header-only file is rejected by the CLI)"))

        # 20 risk-management: anchored risks, fleet KRIs (scores assessed)
        def risk():
            risks_spec = [
                ("R1", "Pi Next deadline miss", "operational",
                 "Pi Next deadline 2027-01-05"),
                ("R2", "Exposed credentials in public repo", "security",
                 ".env exposure"),
                ("R3", "Checkout blocked by missing secrets", "financial",
                 "no checkout secrets"),
                ("R4", "Replit project deletion deadline", "operational",
                 "Replit personal projects delete 2027-01-15"),
                ("R5", "Cancelled merchant auto-pay still live", "financial",
                 "Bumper auto-pay still live"),
            ]
            risks = []
            for rid, title, cat, needle in risks_spec:
                anchor(memory, needle, what=title)
                risks.append({"id": rid, "title": title, "category": cat,
                              "likelihood": 3, "impact": 4, "status": "open",
                              "owner": "owner", "control_ids": ["C1"],
                              "last_review": AS_OF,
                              "review_interval_days": 7})
            p = r.write("risk.json", {
                "risks": risks,
                "controls": [{"id": "C1", "name": "Fail-closed gates + "
                              "deadline tracking", "type": "detective",
                              "effectiveness": "partial", "owner": "owner"}],
                "kris": [
                    {"id": "K1", "name": "Gated fleet agents", "risk_id": "R1",
                     "value": live_counts.get("gated", 0), "amber": 5,
                     "red": 20, "direction": "above", "unit": "agents"},
                    {"id": "K2", "name": "Supplied-data fleet agents",
                     "risk_id": "R1", "value": live_counts.get("supplied", 0),
                     "amber": 50, "red": 100, "direction": "above",
                     "unit": "agents"}],
                "appetite": {"operational": 9, "financial": 6,
                             "security": 6}})
            out = r.cli("risk-management-agent", "-m", "riskmgmt",
                        "summary", p)
            return {"risks": out.get("risk_count", len(risks)),
                    "controls": 1, "kris": 2,
                    "gated_agents": live_counts.get("gated", 0),
                    "supplied_agents": live_counts.get("supplied", 0)}
        attempt("risk-management-agent",
                "MEMORY.md anchored risks + fleet-live KRI counts "
                "(likelihood/impact are adapter assessment, not records)",
                risk)

        # 21 root-cause-analysis: documented Gmail false-empty incident
        def rca():
            anchor(agents_md, "Gmail CLI multi-account",
                   "false-empty caused real UPS hire/cancellation emails",
                   what="Gmail false-empty incident")
            p = r.write("rca.json", {
                "title": "Gmail bare search false-empty withheld real mail",
                "severity": "SEV-3", "started_at": "2026-12-14",
                "as_of": AS_OF,
                "summary": "Bare Gmail search returned no messages for mail "
                           "that existed in the main mailbox.",
                "impact": "Real hire/cancellation emails were mislabeled "
                          "and withheld three times.",
                "detection": "Explicit-account re-search found the mail.",
                "problem": "Empty search result treated as nonexistent mail",
                "whys": ["Bare call did not select an explicit account",
                         "No account was flagged default, so the bare "
                         "search missed the main mailbox",
                         "The empty result was trusted without an "
                         "explicit-account recheck"],
                "contributing_factors": [],
                "timeline": [{"time": "2026-12-14",
                              "event": "False-empty bare search observed"}],
                "what_went_well": [], "what_went_badly": [],
                "where_we_got_lucky": [],
                "corrective_actions": [{
                    "id": "A1",
                    "action": "Always pass explicit account; re-search "
                              "before calling mail nonexistent",
                    "owner": "owner", "due": None, "status": "done",
                    "priority": "high"}]})
            r.cli("root-cause-analysis-agent", "-m", "rcaagent", "postmortem",
                  p, "--as-of", AS_OF)
            return {"incidents": 1, "whys": 3, "corrective_actions": 1,
                    "actions_done": 1}
        attempt("root-cause-analysis-agent",
                "AGENTS.md lesson: Gmail multi-account false-empty "
                "2026-12-14 and its corrective rule", rca)

        # 22 sales-crm: Agency Sales Dashboard empty 0/0
        def sales():
            anchor(memory, "Agency Sales Dashboard** empty 0/0",
                   what="Agency dashboard 0/0")
            p = r.write("deals.csv", "id,name,company,stage,value\n")
            out = r.cli("sales-crm-agent", "-m", "salescrm", "analyze", p,
                        "--as-of", AS_OF)
            return {"deals": out.get("coverage", {}).get("rows", 0),
                    "leads": 0}
        attempt("sales-crm-agent",
                "MEMORY.md: Agency Sales Dashboard empty 0/0, awaiting "
                "first real lead/deal", sales)

        # 23 tax: standard deadline calendar for the current year
        def tax():
            out = r.cli("tax-agent", "-m", "taxagent", "deadlines",
                        "--year", str(TODAY.year), "--as-of", AS_OF)
            deadlines = out.get("deadlines", [])
            return {"deadlines": len(deadlines),
                    "upcoming": sum(1 for d in deadlines
                                    if isinstance(d.get("days_until"), int)
                                    and d["days_until"] >= 0)}
        attempt("tax-agent",
                "tax-agent standard deadline calendar (verify dates; no "
                "income/deduction records supplied)", tax)

        # 24 workplace-investigation: solo zero not accepted by CLI
        results.append(not_ok(
            "workplace-investigation-agent",
            "solo operator, no workplace cases on record in MEMORY.md/topics",
            "exact record needed: cases.csv data rows with case_id,title,"
            "category,status,opened_date (header-only/zero-case file is "
            "rejected by the CLI, exit 2, so honest zero cannot populate it)"))

    return results


if __name__ == "__main__":
    rows = run()
    for row in rows:
        print(f"{row['agent']}: {'OK' if row['ok'] else 'NOT-OK'} "
              f"{row['summary']}" + (f" error={row['error']}"
                                     if row["error"] else ""))
    print(f"total={len(rows)} ok={sum(r['ok'] for r in rows)} "
          f"not_ok={sum(not r['ok'] for r in rows)}")
