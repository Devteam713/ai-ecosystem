#!/usr/bin/env python3
"""Owner-records adapter, final business subset (4 supplied agents).

Honest-zero registers from Erik's REAL context only (MEMORY.md +
memory/topics, anchor-checked at run time): no A/B experiments run,
no BD partners/deals, no referral/affiliate program, solo operator
with no workplace cases. No visitors/conversions/partners/referrals/
cases are invented.

CLI empty-register behaviour (verified 2026-12-31):
- partnerships-bd: empty JSON book accepted by every command -> ok.
- referral-affiliate: `program` accepts {"programs": []} (programs=[])
  -> ok. register/commissions/payouts/fraud reject header-only files.
- growth-experiments: backlog/results/learnings reject header-only
  CSV and [] JSON (exit 2, "no data rows"); score/significance/
  sample-size would need invented ICE/baseline inputs -> not-ok.
- workplace-investigation: cases/interviews/matrix/findings/timeline
  all reject header-only CSV and [] JSON (exit 2) -> not-ok.
The {"<key>": []} dict trick is NOT used for the row CLIs: ingest
treats an unrecognized dict as one all-null row (coverage rows=1,
e.g. total_referrals=1), which would fake a record.

Summaries are counts only (numeric). Inputs live in a temp dir,
deleted after the run. Does not touch live.py/feed; pushes nothing.

run() -> list[{agent, ok, source, summary, error}]
"""
from __future__ import annotations

import datetime
import json
import os
import subprocess
import tempfile

WS = os.path.expanduser("~/workspace")
HOME = os.path.expanduser("~")
AS_OF = datetime.date.today().isoformat()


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


class Runner:
    def __init__(self, tmp):
        self.tmp = tmp

    def write(self, name, obj):
        path = os.path.join(self.tmp, name)
        with open(path, "w") as f:
            f.write(obj if isinstance(obj, str) else json.dumps(obj))
        return path

    def cli(self, agent, *args):
        """Return (exit_code, parsed_json_or_None, stderr_tail)."""
        p = subprocess.run(["python3", *args], cwd=os.path.join(WS, agent),
                           capture_output=True, text=True, timeout=60)
        try:
            out = json.loads(p.stdout)
        except Exception:
            out = None
        err = p.stderr.strip().replace(self.tmp + "/", "")[-200:]
        return p.returncode, out, err

    def cli_ok(self, agent, *args):
        code, out, err = self.cli(agent, *args)
        if code != 0:
            raise Missing(f"CLI exit {code}: {err}")
        return out if out is not None else {}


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
    pi_apps = read("memory/topics/pi-apps.md")
    results = []

    with tempfile.TemporaryDirectory(prefix="owner-records-final-business-") as tmp:
        r = Runner(tmp)

        def attempt(agent, source, fn):
            try:
                results.append(ok(agent, source, fn()))
            except Missing as e:
                results.append(not_ok(agent, source, str(e)))
            except Exception as e:  # fail closed, never invented
                results.append(not_ok(agent, source,
                                      f"{type(e).__name__}: {e}"))

        # 1 growth-experiments: no experiments run; CLI rejects honest zero.
        # Actually probe every row command with a header-only register so
        # this stays true if the CLI later learns to accept empty input.
        def growth():
            anchor(memory, "Growth hacking all three (no fake engagement)",
                   "ad packs built, nothing posted",
                   what="growth activity with no experiment metrics")
            header = ("id,name,hypothesis,impact,confidence,ease,status,"
                      "owner,metric,control_conversions,control_visitors,"
                      "variant_conversions,variant_visitors,result,"
                      "learning,decision\n")
            p = r.write("experiments.csv", header)
            tried = []
            for cmd in ("backlog", "results", "learnings"):
                code, out, err = r.cli("growth-experiments-agent", "-m",
                                       "growthexp", cmd, p)
                if code == 0 and isinstance(out, dict):
                    rows = out.get("coverage", {}).get("rows", 0)
                    if rows == 0:
                        return {"experiments": 0, "ranked": 0,
                                "learnings": 0}
                tried.append(f"{cmd} exit {code} ({err})")
            raise Missing(
                "CLI rejects honest zero register: " + "; ".join(tried) +
                ". score/significance/sample-size need invented ICE/"
                "visitor/baseline inputs, so no alternative command "
                "accepts zero. Exact record needed: experiments.csv "
                "data rows (id,name,status,control_visitors,"
                "control_conversions,variant_visitors,"
                "variant_conversions) once a real experiment runs.")
        attempt("growth-experiments-agent",
                "MEMORY.md: growth hacking all three Pi apps (no fake "
                "engagement), ad packs built/nothing posted; no A/B "
                "experiment rows or visitor/conversion metrics on record",
                growth)

        # 2 partnerships-bd: empty book accepted by all commands.
        def partnerships():
            anchor(memory, "Agency Sales Dashboard** empty 0/0",
                   "awaits first real lead/deal",
                   what="no deals/leads on record")
            p = r.write("partners.json", {"partners": [], "deals": [],
                                          "referrals": [],
                                          "comarketing": []})
            reg = r.cli_ok("partnerships-bd-agent", "-m", "partnerships",
                           "partners", p, "--as-of", AS_OF)
            pipe = r.cli_ok("partnerships-bd-agent", "-m", "partnerships",
                            "pipeline", p, "--as-of", AS_OF)
            refs = r.cli_ok("partnerships-bd-agent", "-m", "partnerships",
                            "referrals", p, "--as-of", AS_OF)
            comk = r.cli_ok("partnerships-bd-agent", "-m", "partnerships",
                            "comarketing", p, "--as-of", AS_OF)
            ren = r.cli_ok("partnerships-bd-agent", "-m", "partnerships",
                           "renewals", p, "--as-of", AS_OF)
            cards = r.cli_ok("partnerships-bd-agent", "-m", "partnerships",
                             "scorecard", p, "--as-of", AS_OF)
            return {"partners": reg.get("total", 0),
                    "deals": pipe.get("deals", 0),
                    "weighted_pipeline": pipe.get("weighted_pipeline", 0),
                    "referrals": refs.get("referrals", 0),
                    "comarketing_tasks": sum(len(comk.get(k, [])) for k in
                                             ("overdue", "upcoming",
                                              "undated")),
                    "renewal_alerts": len(ren.get("alerts", [])),
                    "scorecards": len(cards) if isinstance(cards, list) else 0}
        attempt("partnerships-bd-agent",
                "MEMORY.md: Agency Sales Dashboard empty 0/0, awaits first "
                "real lead/deal; no partner agreements on record (platform "
                "vendors are procurement, not BD partners); empty JSON "
                "book accepted by CLI",
                partnerships)

        # 3 referral-affiliate: program tracker accepts {"programs": []}.
        def referral():
            anchor(pi_apps, "Phase 2 retention/referral Dec 23–30",
                   what="Pi Next referral plan phase (plan only)")
            anchor(memory, "Growth hacking all three (no fake engagement)",
                   what="no fake engagement rule")
            p = r.write("program.json", {"programs": []})
            out = r.cli_ok("referral-affiliate-agent", "-m",
                           "referralagent", "program", p)
            return {"programs": len(out.get("programs", []))}
        attempt("referral-affiliate-agent",
                "memory/topics/pi-apps.md: Pi Next Phase 2 retention/"
                "referral was a plan phase only; no referral/affiliate "
                "program config or referral rows on record. CLI program "
                "command accepts {\"programs\": []}; register/commissions/"
                "payouts/fraud reject header-only referral files (exit 2)",
                referral)

        # 4 workplace-investigation: solo, zero cases; CLI rejects zero.
        def workplace():
            headers = {
                "cases": "case_id,title,category,status,opened_date,"
                         "closed_date,priority,due_date\n",
                "interviews": "interview_id,case_id,interviewee,role,"
                              "interviewer,date,notes_summary,follow_up\n",
                "matrix": "allegation_id,case_id,allegation,evidence_ref,"
                          "evidence_type,stance,determination\n",
                "findings": "allegation_id,case_id,allegation,"
                            "evidence_ref,evidence_type,stance,"
                            "determination\n",
                "timeline": "date,case_id,event,source_ref\n",
            }
            tried = []
            for cmd, header in headers.items():
                p = r.write(f"{cmd}.csv", header)
                code, out, err = r.cli("workplace-investigation-agent",
                                       "-m", "workplaceinv", cmd, p)
                if code == 0 and isinstance(out, dict):
                    rows = out.get("coverage", {}).get("rows", 0)
                    if rows == 0:
                        return {"cases": 0, "interviews": 0,
                                "allegations": 0, "events": 0}
                tried.append(f"{cmd} exit {code} ({err})")
            raise Missing(
                "CLI rejects honest zero register: " + "; ".join(tried) +
                ". No list/report/plan alternative exists; every command "
                "needs data rows. Exact record needed: cases.csv data "
                "rows (case_id,title,category,status,opened_date) if a "
                "real workplace case ever exists.")
        attempt("workplace-investigation-agent",
                "solo operator; MEMORY.md/memory/topics searched "
                "2026-12-31: no workplace cases/interviews/allegations "
                "on record (legal matters are case-management, not "
                "workplace investigations)",
                workplace)

    return results


if __name__ == "__main__":
    rows = run()
    for row in rows:
        print(f"{row['agent']}: {'OK' if row['ok'] else 'NOT-OK'} "
              f"{row['summary']}" + (f" error={row['error']}"
                                     if row["error"] else ""))
    print(f"total={len(rows)} ok={sum(r['ok'] for r in rows)} "
          f"not_ok={sum(not r['ok'] for r in rows)}")
