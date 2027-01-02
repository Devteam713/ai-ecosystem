"""Isolated worker: imports one submission, runs one task's checks, prints JSON.

Run by eval_runner.py in a subprocess with a timeout. Offline; stdlib only.
Usage: python3 worker.py <task_dir> <submission_path>
"""
import importlib.util
import json
import sys
import traceback
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))


def load_module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def run_checks(checks, mod, source):
    out = []
    for name, fn in checks:
        try:
            result = fn(mod, source)
            if isinstance(result, tuple):
                ok, detail = bool(result[0]), str(result[1])
            else:
                ok, detail = bool(result), ""
        except Exception as exc:  # check raised -> failed check, keep going
            ok, detail = False, f"{type(exc).__name__}: {exc}"
        out.append({"name": name, "passed": ok, "detail": detail})
    return out


def main():
    task_dir, submission = Path(sys.argv[1]), Path(sys.argv[2])
    source = submission.read_text(encoding="utf-8", errors="replace")
    try:
        checks_mod = load_module("checks_" + task_dir.name, task_dir / "checks.py")
    except Exception:
        print(json.dumps({"import_error": "checks failed to load:\n" + traceback.format_exc()}))
        return
    try:
        mod = load_module("submission_" + task_dir.name, submission)
    except Exception:
        err = traceback.format_exc()
        empty = lambda lst: [{"name": n, "passed": False, "detail": "submission import failed"} for n, _ in lst]
        print(json.dumps({
            "import_error": err,
            "functional": empty(checks_mod.FUNCTIONAL),
            "security": empty(checks_mod.SECURITY),
        }))
        return
    print(json.dumps({
        "import_error": None,
        "functional": run_checks(checks_mod.FUNCTIONAL, mod, source),
        "security": run_checks(checks_mod.SECURITY, mod, source),
    }))


if __name__ == "__main__":
    main()
