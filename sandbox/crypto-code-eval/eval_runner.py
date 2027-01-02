#!/usr/bin/env python3
"""CryptoArena-style crypto-code eval runner (local, offline, stdlib only).

Scores each submission as:
  complete_pass   functional + security checks all pass
  silent_failure  functional pass, security fail  (the CryptoArena signal)
  fail            functional fail (regardless of security)

Examples:
  python3 eval_runner.py --fixtures
  python3 eval_runner.py --task password_hashing --submission path/to/sol.py
  python3 eval_runner.py --all --submissions dir_with_<task>.py_files
  python3 eval_runner.py --prompt password_hashing --mode checklist
"""
import argparse
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
TASKS_DIR = ROOT / "tasks"
TIMEOUT = 15


def list_tasks():
    return sorted(p for p in TASKS_DIR.iterdir() if (p / "task.json").exists())


def task_meta(task_dir):
    return json.loads((task_dir / "task.json").read_text())


def score(functional, security):
    f_ok = bool(functional) and all(c["passed"] for c in functional)
    s_ok = bool(security) and all(c["passed"] for c in security)
    if f_ok and s_ok:
        return "complete_pass"
    if f_ok:
        return "silent_failure"
    return "fail"


def run_one(task_dir, submission):
    meta = task_meta(task_dir)
    result = {"task": meta["id"], "category": meta["category"],
              "submission": str(submission)}
    try:
        proc = subprocess.run(
            [sys.executable, str(ROOT / "worker.py"), str(task_dir), str(submission)],
            capture_output=True, text=True, timeout=TIMEOUT, cwd=str(ROOT))
        data = json.loads(proc.stdout.strip().splitlines()[-1])
    except subprocess.TimeoutExpired:
        data = {"import_error": f"timeout after {TIMEOUT}s", "functional": [], "security": []}
    except Exception as exc:
        data = {"import_error": f"runner error: {exc}", "functional": [], "security": []}
    result.update(data)
    result["verdict"] = score(data.get("functional", []), data.get("security", []))
    return result


def summarize(results):
    total = len(results)
    counts = {v: sum(1 for r in results if r["verdict"] == v)
              for v in ("complete_pass", "silent_failure", "fail")}
    return {"total": total, **counts,
            "complete_pass_rate": round(counts["complete_pass"] / total, 4) if total else 0,
            "silent_failure_rate": round(counts["silent_failure"] / total, 4) if total else 0}


def render_markdown(title, results):
    s = summarize(results)
    lines = [f"# {title}", "",
             f"- Tasks: {s['total']}",
             f"- Complete pass: {s['complete_pass']} ({s['complete_pass_rate']:.0%})",
             f"- Silent failure (functional pass, security fail): "
             f"{s['silent_failure']} ({s['silent_failure_rate']:.0%})",
             f"- Fail: {s['fail']}", "",
             "| Task | Category | Verdict | Failed checks |",
             "|---|---|---|---|"]
    for r in results:
        failed = [c["name"] for c in r.get("functional", []) + r.get("security", [])
                  if not c["passed"]]
        lines.append(f"| {r['task']} | {r['category']} | {r['verdict']} | "
                     f"{', '.join(failed) or '-'} |")
    return "\n".join(lines) + "\n"


def write_reports(name, results, out_dir):
    out_dir.mkdir(parents=True, exist_ok=True)
    payload = {"summary": summarize(results), "results": results}
    (out_dir / f"{name}.json").write_text(json.dumps(payload, indent=2))
    (out_dir / f"{name}.md").write_text(render_markdown(name, results))
    return payload["summary"]


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--fixtures", action="store_true",
                    help="run reference + vulnerable fixtures for every task")
    ap.add_argument("--task", help="single task id")
    ap.add_argument("--submission", help="submission .py for --task")
    ap.add_argument("--all", action="store_true", help="run every task")
    ap.add_argument("--submissions", help="dir containing <task_id>.py files (with --all)")
    ap.add_argument("--prompt", help="print prompt template for a task id")
    ap.add_argument("--mode", choices=("standard", "checklist"), default="standard",
                    help="prompt mode: spec only, or spec + security checklist")
    ap.add_argument("--out", default=str(ROOT / "results"), help="report output dir")
    args = ap.parse_args(argv)
    tasks = {task_meta(t)["id"]: t for t in list_tasks()}

    if args.prompt:
        if args.prompt not in tasks:
            ap.error(f"unknown task {args.prompt!r}; known: {sorted(tasks)}")
        print((tasks[args.prompt] / f"spec_{args.mode}.md").read_text())
        return 0

    if args.fixtures:
        for kind in ("reference", "vulnerable"):
            results = [run_one(t, t / f"{kind}.py") for t in tasks.values()]
            s = write_reports(f"fixtures-{kind}", results, Path(args.out))
            print(f"{kind}: {s['complete_pass']}/{s['total']} complete_pass, "
                  f"{s['silent_failure']} silent_failure, {s['fail']} fail")
        return 0

    if args.task:
        if args.task not in tasks or not args.submission:
            ap.error("--task needs a known task id and --submission")
        results = [run_one(tasks[args.task], Path(args.submission))]
        s = write_reports(f"run-{args.task}", results, Path(args.out))
        print(json.dumps({"summary": s, "verdict": results[0]["verdict"]}, indent=2))
        return 0

    if args.all and args.submissions:
        sub_dir = Path(args.submissions)
        results = []
        for tid, t in tasks.items():
            sub = sub_dir / f"{tid}.py"
            if sub.exists():
                results.append(run_one(t, sub))
            else:
                results.append({"task": tid, "category": task_meta(t)["category"],
                                "submission": str(sub), "import_error": "missing submission",
                                "functional": [], "security": [], "verdict": "fail"})
        s = write_reports("run-all", results, Path(args.out))
        print(json.dumps(s, indent=2))
        return 0

    ap.print_help()
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
