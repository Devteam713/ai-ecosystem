#!/usr/bin/env python3
"""Team demo: all 4 Problem-Solving Swarm CLIs on one shared board.

Creates a labeled SYNTHETIC board in a temp dir, then invokes each
sibling agent CLI sequentially via the shared JSON file:
coordinator init/ready/update -> researcher evidence/gaps/score ->
critic critique/verify/debate -> synthesizer propose/vote/consensus/
synthesize. Prints the final synthesis as JSON.

Sibling lookup works in both layouts:
  ~/workspace/<agent>/            (workspace layout)
  agents/<agent>/                 (repo layout)
This script lives in examples/ and may use subprocess; agent code
itself never does.
"""
import json
import subprocess
import sys
import tempfile
from pathlib import Path

AGENTS = {
    "coordinator": ("swarm-coordinator-agent", "swarmcoordinator"),
    "researcher": ("swarm-researcher-agent", "swarmresearcher"),
    "critic": ("swarm-critic-agent", "swarmcritic"),
    "synthesizer": ("swarm-synthesizer-agent", "swarmsynthesizer"),
}


def agent_dir(dirname):
    here = Path(__file__).resolve()
    candidates = [
        here.parent.parent.parent / dirname,          # workspace/repo
        Path.home() / "workspace" / dirname,          # ~/workspace
        here.parent.parent / dirname,
    ]
    for c in candidates:
        if (c / dirname.replace("-agent", "")).exists() or \
                any((c / pkg).exists() for _, pkg in AGENTS.values()
                    if _ == dirname):
            return c
        if c.is_dir() and any(p.is_dir() for p in c.iterdir()):
            # package dir present?
            for name, pkg in AGENTS.values():
                if name == dirname and (c / pkg).is_dir():
                    return c
    raise SystemExit(f"sibling agent not found: {dirname} "
                     f"(looked in {[str(c) for c in candidates]})")


def run(role, *args):
    dirname, pkg = AGENTS[role]
    cwd = agent_dir(dirname)
    proc = subprocess.run(
        [sys.executable, "-m", pkg, *args], cwd=cwd,
        capture_output=True, text=True)
    if proc.returncode != 0:
        raise SystemExit(f"{role} {' '.join(args)} failed "
                         f"({proc.returncode}): {proc.stdout} "
                         f"{proc.stderr}")
    return json.loads(proc.stdout)


def main():
    steps = []
    with tempfile.TemporaryDirectory() as tmp:
        board = str(Path(tmp) / "board.json")
        steps.append(("coordinator init", run(
            "coordinator", "init", board, "--synthetic",
            "--problem",
            "Synthetic demo: fix the slow dashboard and choose a "
            "caching approach")))
        steps.append(("coordinator ready", run(
            "coordinator", "ready", board)))
        steps.append(("researcher evidence T1", run(
            "researcher", "evidence", board, "--task", "T1",
            "--claim", "Synthetic baseline latency is 900ms",
            "--source", "synthetic measurement log",
            "--confidence", "0.8")))
        steps.append(("coordinator update T1 done", run(
            "coordinator", "update", board, "--task", "T1",
            "--status", "done")))
        steps.append(("researcher evidence T2", run(
            "researcher", "evidence", board, "--task", "T2",
            "--claim", "Synthetic bottleneck is repeated DB queries",
            "--source", "synthetic benchmark", "--confidence",
            "0.75")))
        steps.append(("coordinator update T2 done", run(
            "coordinator", "update", board, "--task", "T2",
            "--status", "done")))
        steps.append(("researcher gaps", run(
            "researcher", "gaps", board)))
        steps.append(("researcher score", run(
            "researcher", "score", board)))
        steps.append(("critic critique T1", run(
            "critic", "critique", board, "--task", "T1",
            "--evidence-score", "8", "--logic-score", "7",
            "--risk-score", "6", "--note",
            "Synthetic critique: baseline reproduced, risk noted")))
        steps.append(("synthesizer propose P1", run(
            "synthesizer", "propose", board, "--text",
            "Synthetic proposal: add a read-through cache",
            "--by", "swarm-researcher-agent")))
        steps.append(("synthesizer propose P2", run(
            "synthesizer", "propose", board, "--text",
            "Synthetic proposal: rewrite the dashboard",
            "--by", "swarm-coordinator-agent")))
        for agent, pid, score in [
                ("swarm-researcher-agent", "P1", "9"),
                ("swarm-critic-agent", "P1", "8"),
                ("swarm-synthesizer-agent", "P1", "8"),
                ("swarm-coordinator-agent", "P1", "7"),
                ("swarm-researcher-agent", "P2", "4"),
                ("swarm-critic-agent", "P2", "3")]:
            steps.append((f"synthesizer vote {pid} {agent}", run(
                "synthesizer", "vote", board, "--proposal", pid,
                "--agent", agent, "--score", score)))
        steps.append(("critic verify", run("critic", "verify", board)))
        steps.append(("critic debate", run("critic", "debate", board)))
        steps.append(("coordinator escalate", run(
            "coordinator", "escalate", board)))
        steps.append(("synthesizer consensus", run(
            "synthesizer", "consensus", board)))
        synthesis = run("synthesizer", "synthesize", board)
        steps.append(("synthesizer synthesize", synthesis))
        final_board = json.loads(Path(board).read_text())
    print(json.dumps({
        "label": "SYNTHETIC team demo -- not a real problem/result",
        "synthetic": True,
        "steps_run": [name for name, _ in steps],
        "final_synthesis": synthesis,
        "board_log": final_board["log"],
    }, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
