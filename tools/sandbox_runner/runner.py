"""Sandbox runner: DRY-RUN PLANNER ONLY. It never executes anything.

This module deliberately contains no ``subprocess`` import. ``plan()``
returns a description of what *would* happen; ``execute()`` always
raises. Any caller that needs real execution must implement it
elsewhere with its own sandboxing and approval — never by changing
this module to run commands.
"""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class DryRunPlan:
    command: str
    cwd: str | None
    steps: list[str] = field(default_factory=list)
    risk_notes: list[str] = field(default_factory=list)
    executed: bool = False


class SandboxRunner:
    """Returns execution plans. Never runs commands."""

    def plan(self, command: str, cwd: str | None = None) -> DryRunPlan:
        if not isinstance(command, str) or not command.strip():
            raise ValueError("command must be a non-empty string")
        notes: list[str] = []
        if any(token in command for token in (";", "&&", "||", "|", "`", "$(")):
            notes.append("command contains shell metacharacters; plan only, not executed")
        if "rm " in command or "rm\t" in command:
            notes.append("command mentions deletion; plan only, not executed")
        return DryRunPlan(
            command=command,
            cwd=cwd,
            steps=[
                "resolve the command against the allowed tool list (not run)",
                f"would run in {cwd or 'the working directory'} (not run)",
                "collect stdout/stderr/exit code (not run)",
            ],
            risk_notes=notes,
            executed=False,
        )

    def execute(self, command: str, cwd: str | None = None):
        raise RuntimeError(
            "sandbox runner is dry-run only; it never executes commands. "
            "Use plan() to inspect what would happen."
        )
