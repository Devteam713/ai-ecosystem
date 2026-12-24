"""CLI: python3 -m releaseeng <demo|add|list|train|bump|changelog|rollback|readiness>
JSON on stdout except changelog (Markdown). Exit 0 ok (NO-GO reported, not an
error), 2 input error. Executes no releases/rollbacks: executed:false always."""
from __future__ import annotations
import argparse, json, sys
from pathlib import Path
from .core import (ReleaseError, add_release, build_changelog, bump_semver,
                   empty_store, load_store, readiness, release_train,
                   rollback_gate, save_store)
from .secrets_guard import SecretRefused
EXAMPLES = Path(__file__).resolve().parent.parent / "examples"
DEFAULT_STORE = "releaseeng-store.json"
def _csv(v): return [x.strip() for x in (v or "").split(",") if x.strip()]
def _load_or_empty(path): return load_store(path) if Path(path).exists() else empty_store()

def main(argv=None) -> int:
    p = argparse.ArgumentParser(prog="releaseeng", description="Release trains, semver, changelogs, rollback gate, readiness. Executes nothing.")
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("demo", help="labeled synthetic sample")
    sp = sub.add_parser("add"); sp.add_argument("--store", default=DEFAULT_STORE)
    sp.add_argument("--version", required=True); sp.add_argument("--train")
    sp.add_argument("--planned-date"); sp.add_argument("--owner"); sp.add_argument("--status", default="planned")
    sp = sub.add_parser("list"); sp.add_argument("--store", default=DEFAULT_STORE)
    sp = sub.add_parser("train"); sp.add_argument("--start", required=True)
    sp.add_argument("--cadence-weeks", type=int, default=2); sp.add_argument("--count", type=int, default=6)
    sp.add_argument("--name", default="train")
    sp = sub.add_parser("bump"); sp.add_argument("version"); sp.add_argument("kind", choices=["major", "minor", "patch"])
    sp = sub.add_parser("changelog"); sp.add_argument("--version", required=True)
    sp.add_argument("--entries", required=True, help="semicolon-separated entries")
    sp.add_argument("--date"); sp.add_argument("--json", action="store_true")
    sp = sub.add_parser("rollback"); sp.add_argument("--pass", dest="passed", default="")
    sp.add_argument("--approver"); sp.add_argument("--version")
    sp = sub.add_parser("readiness"); sp.add_argument("--pass", dest="passed", default="")
    sp.add_argument("--version")
    a = p.parse_args(argv)
    try:
        if a.cmd == "demo":
            store = load_store(EXAMPLES / "synthetic_store.json")
            out = {"demo": True, "data_label": "SYNTHETIC SAMPLE DATA - generated records, not Erik's or any real release history",
                   "releases": store["releases"],
                   "train_example": release_train("2027-01-04", cadence_weeks=2, count=4),
                   "changelog_example": build_changelog("1.3.0", ["feat: add export", "fix: null crash on save", "docs: update runbook"], on="2027-01-04"),
                   "rollback_gate_example": rollback_gate(
                       ["trigger_confirmed", "previous_version_identified", "data_compatibility_checked",
                        "comms_drafted", "approver_named", "post_rollback_verification_planned"],
                       approver="synthetic-approver", version="1.2.0"),
                   "readiness_example": readiness(["tests_pass", "changelog_ready", "rollback_plan", "monitoring_ready", "approver_named"], version="1.3.0")}
        elif a.cmd == "add":
            store = _load_or_empty(a.store)
            out = add_release(store, a.version, a.train, a.planned_date, a.owner, a.status)
            save_store(a.store, store)
        elif a.cmd == "list": out = load_store(a.store)
        elif a.cmd == "train": out = release_train(a.start, a.cadence_weeks, a.count, a.name)
        elif a.cmd == "bump": out = {"from": a.version, "kind": a.kind, "to": bump_semver(a.version, a.kind)}
        elif a.cmd == "changelog":
            out = build_changelog(a.version, a.entries.split(";"), on=a.date)
            if not a.json:
                print(out["markdown"] or f"unavailable: {out['reason']}"); return 0
        elif a.cmd == "rollback": out = rollback_gate(_csv(a.passed), approver=a.approver, version=a.version)
        else: out = readiness(_csv(a.passed), version=a.version)
    except (ReleaseError, SecretRefused, ValueError) as e:
        print(f"error: {e}", file=sys.stderr); return 2
    print(json.dumps(out, indent=2)); return 0
