"""CLI: JSON on stdout (report = Markdown by default).
Exit 0 ok (unavailable reported in-band), 2 usage/input error."""
from __future__ import annotations
import argparse
import json
import sys
from pathlib import Path
from .hashing import verify_hash
from .report import Store, forensics_summary, render_markdown
from .safety import sanitize_obj
from .timeline import build_timeline, load_events

EXAMPLES = Path(__file__).resolve().parent.parent / "examples"
DEFAULT_STATE = "forensics-state.json"


def _out(obj):
    print(json.dumps(sanitize_obj(obj), indent=2, default=str))
    return 0


def demo() -> dict:
    store = Store()
    store.synthetic = True
    artifact_file = EXAMPLES / "synthetic_artifact.txt"
    art = store.artifacts.add(
        "synthetic_artifact.txt", source_host="ws-01.example",
        file_path=str(artifact_file), collector="example-analyst",
        collected_at="2026-12-23T09:00:00+00:00",
        description="Synthetic supplied artifact for the demo",
        artifact_id="SYNTH-ART-1")
    store.artifacts.add(
        "synthetic_export.json (hash only)", source_host="srv-01.example",
        sha256="a" * 64, collector="example-analyst",
        collected_at="2026-12-23T09:05:00+00:00",
        description="Synthetic hash-only registration; the all-a hash is "
                    "invented sample data, not a real file",
        artifact_id="SYNTH-ART-2")
    store.custody.add("SYNTH-ART-1", "received", "example-analyst",
                      at="2026-12-23T09:10:00+00:00",
                      note="Synthetic receipt")
    store.custody.add("SYNTH-ART-1", "transfer", "example-analyst",
                      from_holder="example-analyst",
                      to_holder="example-reviewer",
                      at="2026-12-23T10:00:00+00:00",
                      note="Synthetic transfer for review")
    store.custody.add("SYNTH-ART-1", "analysis", "example-reviewer",
                      at="2026-12-23T11:00:00+00:00",
                      note="Synthetic hash verification + timeline build")
    store.notes.add(
        "Synthetic: artifact hash verified against the supplied file; "
        "rare source 198.51.100.7 appears in the supplied events",
        artifact_id="SYNTH-ART-1", finding=True, confidence="medium",
        severity="low", analyst="example-reviewer",
        at="2026-12-23T11:30:00+00:00")
    events, meta = load_events(str(EXAMPLES / "synthetic_events.json"))
    return {
        "synthetic": True,
        "note": "SYNTHETIC demo data, not real artifacts or events",
        "hash_verification": verify_hash(str(artifact_file),
                                         art["sha256"]),
        "timeline": {**meta, **build_timeline(events, gap_hours=24)},
        "summary": forensics_summary(store),
    }


def main(argv=None) -> int:
    p = argparse.ArgumentParser(
        prog="forensics",
        description="Defensive artifact analysis over supplied artifacts "
                    "only (authorized targets only; no disk imaging, no "
                    "memory acquisition, no network).")
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("demo", help="labeled synthetic sample")
    sp = sub.add_parser("artifact-add")
    sp.add_argument("name")
    sp.add_argument("--source-host")
    group = sp.add_mutually_exclusive_group(required=True)
    group.add_argument("--sha256", help="precomputed SHA-256 (64 hex)")
    group.add_argument("--file", help="local file to hash in place")
    sp.add_argument("--collector")
    sp.add_argument("--collected-at", help="ISO timestamp")
    sp.add_argument("--description")
    sp.add_argument("--id", dest="artifact_id")
    sp.add_argument("--state", default=DEFAULT_STATE)
    sp = sub.add_parser("artifact-list")
    sp.add_argument("--state", default=DEFAULT_STATE)
    sp = sub.add_parser("verify-hash",
                        help="recompute a local file hash and compare")
    sp.add_argument("file")
    vgroup = sp.add_mutually_exclusive_group(required=True)
    vgroup.add_argument("--expected", help="expected SHA-256 (64 hex)")
    vgroup.add_argument("--artifact-id",
                        help="compare against a registered artifact")
    sp.add_argument("--state", default=DEFAULT_STATE)
    sp = sub.add_parser("timeline",
                        help="build a timeline from supplied events")
    sp.add_argument("file")
    sp.add_argument("--gap-hours", type=float, default=24.0)
    sp = sub.add_parser("custody-add")
    sp.add_argument("artifact_id")
    sp.add_argument("action",
                    choices=["received", "transfer", "analysis",
                             "stored", "released"])
    sp.add_argument("--actor", required=True)
    sp.add_argument("--from", dest="from_holder")
    sp.add_argument("--to", dest="to_holder")
    sp.add_argument("--at", help="ISO timestamp")
    sp.add_argument("--note")
    sp.add_argument("--state", default=DEFAULT_STATE)
    sp = sub.add_parser("custody-list")
    sp.add_argument("--artifact-id")
    sp.add_argument("--state", default=DEFAULT_STATE)
    sp = sub.add_parser("custody-verify")
    sp.add_argument("--state", default=DEFAULT_STATE)
    sp = sub.add_parser("note-add")
    sp.add_argument("note")
    sp.add_argument("--artifact-id")
    sp.add_argument("--finding", action="store_true")
    sp.add_argument("--confidence", choices=["high", "medium", "low"])
    sp.add_argument("--severity",
                    choices=["critical", "high", "medium", "low", "info"])
    sp.add_argument("--analyst")
    sp.add_argument("--state", default=DEFAULT_STATE)
    sp = sub.add_parser("note-list")
    sp.add_argument("--artifact-id")
    sp.add_argument("--findings-only", action="store_true")
    sp.add_argument("--state", default=DEFAULT_STATE)
    for name in ("summary", "report"):
        sp = sub.add_parser(name)
        sp.add_argument("--state", default=DEFAULT_STATE)
        if name == "report":
            sp.add_argument("--format", choices=["md", "json"], default="md")
    args = p.parse_args(argv)
    try:
        if args.cmd == "demo":
            return _out(demo())
        if args.cmd == "timeline":
            events, meta = load_events(args.file)
            return _out({"synthetic": meta["synthetic"], **meta,
                         **build_timeline(events,
                                          gap_hours=args.gap_hours)})
        store = Store(args.state)
        if args.cmd == "artifact-add":
            result = {"artifact": store.artifacts.add(
                args.name, source_host=args.source_host,
                sha256=args.sha256, file_path=args.file,
                collector=args.collector, collected_at=args.collected_at,
                description=args.description,
                artifact_id=args.artifact_id)}
        elif args.cmd == "artifact-list":
            result = {"synthetic": store.synthetic,
                      **store.artifacts.summary(),
                      "artifacts": store.artifacts.list()}
        elif args.cmd == "verify-hash":
            expected = args.expected
            if args.artifact_id:
                expected = store.artifacts.get(args.artifact_id)["sha256"]
            result = {"artifact_id": args.artifact_id,
                      **verify_hash(args.file, expected)}
            return _out(result)  # read-only; nothing to save
        elif args.cmd == "custody-add":
            store.artifacts.get(args.artifact_id)  # must be registered
            result = {"custody_entry": store.custody.add(
                args.artifact_id, args.action, args.actor,
                from_holder=args.from_holder, to_holder=args.to_holder,
                at=args.at, note=args.note)}
        elif args.cmd == "custody-list":
            result = {"synthetic": store.synthetic,
                      "entries": store.custody.list(args.artifact_id),
                      "verification": store.custody.verify()}
        elif args.cmd == "custody-verify":
            return _out(store.custody.verify())
        elif args.cmd == "note-add":
            if args.artifact_id:
                store.artifacts.get(args.artifact_id)
            result = {"note": store.notes.add(
                args.note, artifact_id=args.artifact_id,
                finding=args.finding, confidence=args.confidence,
                severity=args.severity, analyst=args.analyst)}
        elif args.cmd == "note-list":
            result = {"synthetic": store.synthetic,
                      "notes": store.notes.list(
                          args.artifact_id,
                          findings_only=args.findings_only),
                      **store.notes.summary()}
        elif args.cmd == "summary":
            result = forensics_summary(store)
        elif args.cmd == "report":
            summary = forensics_summary(store)
            if args.format == "json":
                return _out(summary)
            print(render_markdown(summary), end="")
            return 0
        store.save()
        return _out(result)
    except (ValueError, KeyError, FileNotFoundError,
            json.JSONDecodeError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
