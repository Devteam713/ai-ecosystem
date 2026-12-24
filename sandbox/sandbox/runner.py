"""Isolated runner: copy an agent to a temp dir, scrub the environment,
run a command with timeout + resource limits, capture everything.

Isolation contract:
- Agent code runs from a throwaway copy; the workspace original is untouched.
- Environment is rebuilt from scratch: PATH + HOME=<temp> + PYTHON* hygiene.
  No API keys, tokens, or account variables are passed through.
- Runtime data files that could hold real values (briefs, profiles, state)
  are excluded from the copy.
- CPU/address-space/file-size rlimits and a wall-clock timeout bound each run.
- stdin is closed; nothing can prompt or read Erik's terminal.
This is process isolation, not a kernel sandbox: agents are Erik's own
stdlib code, additionally static-scanned for network/exec imports.
"""
from __future__ import annotations

import os
import resource
import shutil
import subprocess
import sys
import tempfile
import time

EXCLUDE_DIRS = {"__pycache__", ".git", "fleet-state", "node_modules"}
EXCLUDE_FILES = {"brief-latest.md", "profile.json", ".env"}
EXCLUDE_SUFFIXES = (".pyc", ".sqlite", ".db")


def _ignore(dirpath, names):
    in_examples = "examples" in dirpath.split(os.sep)
    return [n for n in names
            if n in EXCLUDE_DIRS or n in EXCLUDE_FILES
            or n.endswith(EXCLUDE_SUFFIXES)
            or (n.endswith(".json") and not in_examples
                and "example" not in n.lower()
                and "synthetic" not in n.lower() and "sample" not in n.lower())]


def _limits(cpu_seconds=25, mem_mb=1024):
    def apply():
        resource.setrlimit(resource.RLIMIT_CPU, (cpu_seconds, cpu_seconds + 5))
        resource.setrlimit(resource.RLIMIT_AS,
                           (mem_mb * 1024 * 1024, mem_mb * 1024 * 1024))
        resource.setrlimit(resource.RLIMIT_FSIZE,
                           (32 * 1024 * 1024, 32 * 1024 * 1024))
        resource.setrlimit(resource.RLIMIT_NOFILE, (256, 256))
    return apply


class Sandbox:
    """One isolated copy of one agent; run many commands inside it."""

    def __init__(self, agent_path, root_package="", siblings=()):
        self.src = agent_path
        self.tmp = tempfile.mkdtemp(prefix="agent-sandbox-")
        # Root-package agents (package dir itself is the agent) keep their
        # package name so relative imports work; run from the parent.
        if siblings:  # preserve workspace-relative layout for sibling deps
            self.work = os.path.join(self.tmp, "rekit", root_package)
            self.cwd = os.path.join(self.tmp, "rekit")
            os.makedirs(os.path.dirname(self.work), exist_ok=True)
            shutil.copytree(agent_path, self.work, ignore=_ignore)
            for sib in siblings:
                shutil.copytree(sib, os.path.join(
                    self.tmp, os.path.basename(sib)), ignore=_ignore)
        else:
            self.work = os.path.join(self.tmp, root_package or "agent")
            self.cwd = self.tmp if root_package else self.work
            shutil.copytree(agent_path, self.work, ignore=_ignore)
        os.makedirs(os.path.join(self.tmp, "workspace"), exist_ok=True)
        self.env = {
            "PATH": os.environ.get("PATH", "/usr/bin:/bin"),
            "HOME": self.tmp,
            "LANG": "C.UTF-8",
            "PYTHONDONTWRITEBYTECODE": "1",
            "PYTHONNOUSERSITE": "1",
            "SANDBOX": "1",
        }

    def run(self, argv, timeout=30):
        """argv without interpreter, e.g. ['-m', 'pkg', 'demo']."""
        start = time.monotonic()
        try:
            proc = subprocess.run(
                [sys.executable] + argv, cwd=self.cwd, env=self.env,
                stdin=subprocess.DEVNULL, capture_output=True, text=True,
                timeout=timeout, preexec_fn=_limits())
            return {"argv": argv, "exit": proc.returncode,
                    "stdout": proc.stdout[-20000:], "stderr": proc.stderr[-8000:],
                    "duration_s": round(time.monotonic() - start, 3),
                    "timed_out": False}
        except subprocess.TimeoutExpired as exc:
            return {"argv": argv, "exit": None,
                    "stdout": (exc.stdout or b"").decode(errors="ignore")[-20000:]
                    if isinstance(exc.stdout, bytes) else (exc.stdout or ""),
                    "stderr": "TIMEOUT", "duration_s": round(time.monotonic() - start, 3),
                    "timed_out": True}

    def write_file(self, name, content):
        path = os.path.join(self.work, name)
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(content)
        return name

    def close(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()
