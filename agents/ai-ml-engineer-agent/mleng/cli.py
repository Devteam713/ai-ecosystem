"""CLI: python3 -m mleng <command> [registry.json] [options]

JSON on stdout, except `report` (Markdown by default). Exit codes:
0 ok (unavailable sections are reported, not errors), 2 usage/input
error with a clean `error: ...` on stderr. Records only - nothing is
trained, evaluated, or deployed.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .deploy import deployment_gate
from .drift import drift_report
from .evals import compare_evals, eval_runs
from .experiments import experiment_log
from .models import model_registry
from .registry import RegistryError, load_registry
from .report import analyze, render_markdown
from .safety import SecretRefused

EXAMPLES = Path(__file__).resolve().parent.parent / "examples"


def _demo() -> dict:
    reg = load_registry(EXAMPLES / "synthetic_registry.json")
    return {
        "demo": True,
        "data_label": "SYNTHETIC SAMPLE DATA - generated example, not "
                      "Erik's or any real system's model records",
        "registry_file": "examples/synthetic_registry.json",
        **analyze(reg),
    }


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(
        prog="mleng",
        description="Model registry, eval tracking/comparison, "
                    "experiment log, deployment checklist gate, drift "
                    "metrics (records only; no training/deploy).")
    sub = p.add_subparsers(dest="cmd", required=True)

    def add(name, help_text):
        sp = sub.add_parser(name, help=help_text)
        sp.add_argument("file", help="registry JSON file")
        return sp

    add("analyze", "coverage + all sections")
    sp = add("models", "model registry (versions/metrics/status)")
    sp.add_argument("--name", default=None, help="filter to one model")
    sp = add("evals", "eval run log")
    sp.add_argument("--model", default=None)
    sp = add("compare", "compare eval runs on a metric (deltas, best)")
    sp.add_argument("--metric", required=True)
    sp.add_argument("--model", default=None)
    sp.add_argument("--direction", choices=["higher", "lower"],
                    default=None,
                    help="override for metrics with unknown direction")
    sp = add("experiments", "experiment log")
    sp.add_argument("--status", default=None)
    sp = add("gate", "deployment checklist gate (no deploy executed)")
    sp.add_argument("--model", default=None)
    sp = add("drift", "PSI + mean-shift drift from supplied distributions")
    sp.add_argument("--feature", default=None)
    sp = add("report", "full report as Markdown or JSON")
    sp.add_argument("--format", choices=["markdown", "json"],
                    default="markdown")
    sp.add_argument("--out", default=None, help="write report to this file")
    sub.add_parser("demo", help="run on the labeled synthetic registry")

    args = p.parse_args(argv)
    try:
        if args.cmd == "demo":
            print(json.dumps(_demo(), indent=2, default=str))
            return 0
        reg = load_registry(args.file)
        if args.cmd == "analyze":
            out = analyze(reg)
        elif args.cmd == "models":
            out = {"coverage": reg.coverage(),
                   "models": model_registry(reg, name=args.name)}
        elif args.cmd == "evals":
            out = eval_runs(reg, model=args.model)
        elif args.cmd == "compare":
            out = compare_evals(reg, args.metric, model=args.model,
                                direction=args.direction)
        elif args.cmd == "experiments":
            out = experiment_log(reg, status=args.status)
        elif args.cmd == "gate":
            out = deployment_gate(reg, model=args.model)
        elif args.cmd == "drift":
            out = drift_report(reg, feature=args.feature)
        elif args.cmd == "report":
            report = analyze(reg)
            text = (json.dumps(report, indent=2, default=str)
                    if args.format == "json" else render_markdown(report))
            if args.out:
                Path(args.out).write_text(text, encoding="utf-8")
                print(json.dumps({"written": args.out,
                                  "format": args.format}))
            else:
                print(text)
            return 0
        else:  # pragma: no cover - argparse restricts choices
            p.error(f"unknown command {args.cmd}")
        print(json.dumps(out, indent=2, default=str))
        return 0
    except (RegistryError, SecretRefused, ValueError, OSError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
