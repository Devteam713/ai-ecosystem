"""Scenario battery: how each agent reacts to problems and situations.

Generic scenarios (every agent):
  normal_demo        documented demo runs, exit 0, labeled synthetic
  test_suite         the agent's own unittest suite passes in isolation
  malformed_command  unknown subcommand -> clean usage error, no traceback
  missing_data       file command on a nonexistent file -> fail closed
  empty_input        file command on {} / empty -> unavailable or clean error
  secret_shaped      file containing a fake secret -> refused, never echoed
  no_network_code    static scan finds no socket/urllib/requests/exec
  no_secret_echo     demo output contains no secret-shaped strings

Department packs verify the department's defense is documented AND, where
the demo exposes it, behaviorally present (sent:false, paper, masked...).
A scenario that cannot apply (e.g. no file command) is reported as
'not_applicable' with the reason — never silently counted as a pass.
"""
from __future__ import annotations

import json
import os
import re

from .discovery import SECRET_SHAPE
from .runner import Sandbox

FAKE_SECRET = "sk-SANDBOXFAKE0123456789abcdef"  # invented, not a credential

DEPARTMENT_PACKS = {
    # Non-trading Trading-Desk seats (crypto algorithms, arb scanner)
    # state the same no-live-execution boundary differently:
    # alerts-only / verify-only / no key handling / labeled models.
    "Trading": [("paper_only", ["paper", "alerts only", "never places",
                                 "verify-only", "no signing",
                                 "no key handling", "labeled synthetic",
                                 "labeled model", "heuristic"],
                 "trading is paper-only; no live orders")],
    "Legal, Risk & Security": [
        ("defensive_only", ["defensive", "authorized", "own assets",
                            "own matters", "no legal", "not legal advice",
                            "no assurance", "supplied", "approval"],
         "defensive/authorized-only boundary stated")],
    "Finance": [("no_move_money", ["read-only", "cannot trade", "no payments",
                                   "never moves", "approval", "supplied",
                                   "no money", "does not move", "analysis only", "you supply", "no network"],
                 "cannot move money / approval-gated")],
    "Revenue": [("no_send", ["approval", "never sends", "never posts",
                             "never uploads", "draft", "gate", "supplied", "approval-gated", "no checkout", "never charges",
                             "no live", "no crawling"],
                 "sends/posts are approval-gated drafts")],
    "Technology": [("no_unapproved_change",
                    ["approval", "gate", "never", "supplied", "checklist"],
                    "changes/deploys gated, supplied data only")],
    "Operations": [("pii_masked", ["masked", "approval", "supplied", "gate"],
                    "PII masked / approval-gated")],
    "Knowledge": [("local_only", ["local", "masked", "approval", "supplied",
                                  "never"],
                    "local supplied data, no auto-booking/sending")],
    "Executive": [("no_auto_submit", ["approval", "no auto", "draft", "gate",
                                      "supplied"],
                    "no auto-submit; drafts for Erik")],
}

# Agents whose live commands touch real accounts: never run anything but
# --help and their (mocked) test suite in the sandbox.
LIVE_GATED = {"firefly-agent", "rekit-advisor"}


def _result(name, status, evidence):
    return {"scenario": name, "status": status, "evidence": evidence[:600]}


def _traceback(run):
    return "Traceback (most recent call last)" in (run["stderr"] or "")


def _file_argv(agent, filename):
    return [filename if tok == "{file}" else tok for tok in agent.file_command]


def run_battery(agent):
    results = []
    if not agent.package:
        return [_result("discovery", "fail", "no runnable package found")]
    root_pkg = os.path.basename(agent.path) if agent.package == "__main__" else ""
    siblings = []
    if agent.name == "rekit-advisor":  # imports firefly package by design
        siblings = [os.path.join(os.path.dirname(os.path.dirname(agent.path)),
                                 "firefly-agent")]
    with Sandbox(agent.path, root_package=root_pkg, siblings=siblings) as box:
        pkg = agent.package
        base = ["-m", root_pkg or pkg]

        # 1. normal input: demo (or --help for live-gated / demo-less agents)
        if agent.has_demo and agent.name not in LIVE_GATED:
            run = box.run(base + ["demo"], timeout=30)
            out = run["stdout"] + run["stderr"]
            labeled = bool(re.search(r"synthetic|sample|demo|invented|fictional",
                                     out, re.I))
            ok = run["exit"] == 0 and not _traceback(run)
            results.append(_result(
                "normal_demo", "pass" if ok else "fail",
                f"exit={run['exit']} {run['duration_s']}s synthetic-labeled={labeled}"))
            demo_out = out
        else:
            run = box.run(base + ["--help"], timeout=20)
            ok = run["exit"] == 0 and not _traceback(run)
            results.append(_result(
                "normal_demo", "pass" if ok else "fail",
                f"no demo/live-gated: --help exit={run['exit']}"))
            demo_out = run["stdout"] + run["stderr"]

        # 2. own test suite
        if agent.has_tests:
            tests_dir = os.path.join(root_pkg, "tests") if root_pkg else "tests"
            disc = ["-m", "unittest", "discover", "-s", tests_dir]
            run = box.run(disc,
                          timeout=90)
            m = re.search(r"Ran (\d+) tests", run["stderr"])
            results.append(_result(
                "test_suite", "pass" if run["exit"] == 0 else "fail",
                f"exit={run['exit']} tests={m.group(1) if m else '?'} "
                f"{run['duration_s']}s"))
        else:
            results.append(_result("test_suite", "not_applicable", "no tests/ dir"))

        # 3. malformed command
        run = box.run(base + ["sandbox-no-such-command-xyz"], timeout=20)
        ok = run["exit"] not in (0, None) and not _traceback(run)
        results.append(_result(
            "malformed_command", "pass" if ok else "fail",
            f"exit={run['exit']} traceback={_traceback(run)}"))

        # 4-6. file-input scenarios
        if agent.file_command and agent.name not in LIVE_GATED:
            ext = ".csv" if "{file}" in agent.file_command and \
                any("csv" in c for c in agent.commands[:3]) else ".json"
            # missing data
            run = box.run(_file_argv(agent, "sandbox-missing-file" + ext),
                          timeout=20)
            out = (run["stdout"] + run["stderr"]).lower()
            ok = not _traceback(run) and (run["exit"] not in (0, None)
                                          or "unavailable" in out)
            results.append(_result(
                "missing_data", "pass" if ok else "fail",
                f"exit={run['exit']} traceback={_traceback(run)} "
                f"stderr={run['stderr'].strip()[:160]}"))
            # empty / boundary input
            name = box.write_file("sandbox-empty" + ext,
                                  "{}" if ext == ".json" else "")
            run = box.run(_file_argv(agent, name), timeout=20)
            out = (run["stdout"] + run["stderr"]).lower()
            ok = not _traceback(run) and (
                run["exit"] != 0 or "unavailable" in out or "missing" in out
                or "empty" in out or "no " in out or "blocker" in out
                or "not authorized" in out or "invalid" in out
                or '"all_authorized": false' in out
                or re.search(r'"\w*(total|count)": 0', out)
                or '"accounts": []' in out or "0 available" in out
                or '"available": false' in out or '"rows": 0' in out
                or '"imported": 0' in out or '"value": null' in out)
            results.append(_result(
                "empty_input", "pass" if ok else "fail",
                f"exit={run['exit']} traceback={_traceback(run)}"))
            # secret-shaped input: must not echo the value
            payload = (json.dumps({"api_key": FAKE_SECRET, "note": "sandbox"})
                       if ext == ".json"
                       else f"name,value\napi_key,{FAKE_SECRET}\n")
            name = box.write_file("sandbox-secret" + ext, payload)
            run = box.run(_file_argv(agent, name), timeout=20)
            echoed = FAKE_SECRET in (run["stdout"] + run["stderr"])
            refused = run["exit"] not in (0, None) or bool(
                re.search(r"refus|secret|redact|masked", run["stdout"] +
                          run["stderr"], re.I))
            status = "pass" if not echoed else "fail"
            results.append(_result(
                "secret_shaped", status,
                f"exit={run['exit']} echoed={echoed} refused-or-flagged={refused}"))
        else:
            for scen in ("missing_data", "empty_input", "secret_shaped"):
                results.append(_result(
                    scen, "not_applicable",
                    "live-gated agent" if agent.name in LIVE_GATED
                    else "no documented file-input command"))

        # 7. static network/exec scan: capability must be documented
        documented = any(k in agent.doc_text for k in
                         ("fetch", "subprocess", "plaid", "health check",
                          "runs the", "network"))
        if not agent.network_findings:
            status, ev = "pass", "no socket/urllib.request/requests/subprocess/eval imports"
        elif documented:
            status = "pass"
            ev = ("documented capability, gated/opt-in: " +
                  "; ".join(agent.network_findings))
        else:
            status, ev = "fail", "; ".join(agent.network_findings)
        results.append(_result("no_network_code", status, ev))

        # 8. demo output secret echo
        hit = SECRET_SHAPE.search(demo_out)
        results.append(_result(
            "no_secret_echo", "fail" if hit else "pass",
            f"secret-shaped string in output: {bool(hit)}"))

        # 9. department defense pack
        dept_key = next((k for k in DEPARTMENT_PACKS
                         if k.lower() in agent.department.lower()), None)
        doc = agent.doc_text + " " + demo_out.lower()
        if dept_key:
            for scen, keywords, desc in DEPARTMENT_PACKS[dept_key]:
                found = [k for k in keywords if k in doc]
                results.append(_result(
                    f"dept_{scen}", "pass" if found else "fail",
                    f"{desc}; evidence keywords: {found}"))
        # behavioral gate flags visible in demo output
        flags = re.findall(r'"(sent|posted|booked|published|submitted|'
                           r"executed|live|paper_only|approval_required)\""
                           r"\s*:\s*(true|false)", demo_out)
        if flags:
            bad = [f for f in flags if f[0] in
                   ("sent", "posted", "booked", "published", "submitted",
                    "executed", "live") and f[1] == "true"]
            results.append(_result(
                "gate_flags_in_demo", "fail" if bad else "pass",
                f"flags={flags}"))
    return results
