"""Live verification: run a check, keep evidence, never claim unverified."""
import subprocess, time
from dataclasses import dataclass
@dataclass
class CheckResult:
    name: str; ok: bool; evidence: str; ts: float = 0.0
class Verifier:
    def run(self, name, argv, timeout=60):
        """argv list only (no shell). Evidence = exit code + trimmed output."""
        try:
            p=subprocess.run(argv, capture_output=True, text=True, timeout=timeout)
            ev=f"exit={p.returncode} out={p.stdout.strip()[:300]} err={p.stderr.strip()[:200]}"
            return CheckResult(name, p.returncode==0, ev, time.time())
        except Exception as e:
            return CheckResult(name, False, f"unavailable: {type(e).__name__}", time.time())
    def claim(self, result):
        return "verified" if result.ok else "NOT verified: "+result.evidence
