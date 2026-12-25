# Security Policy

## Boundaries

- Security agents in this repository are **defensive / authorized-target
  only**: detection, triage, hardening, adversary-emulation *planning*, and
  detection validation against the owner's own assets, registered targets,
  or published bug-bounty scope with the owner's own accounts.
- No exploit execution, payloads, credential attacks, malware, evasion
  tooling, or third-party scanning is provided or accepted.
- Trading agents are paper-only. No agent sends messages, posts, trades,
  or moves money without an explicit human approval gate.
- Secrets never belong in this repository or in chat. `.env.example` holds
  placeholders only; real values come from the environment or a secrets
  manager. Any exposed credential must be rotated first, then purged.

## Reporting a vulnerability

Please report suspected vulnerabilities privately to the repository owner
via GitHub (Security tab → "Report a vulnerability" if enabled, otherwise
open an issue asking for a private contact — do not include exploit details
or secrets in a public issue).

## Supported versions

This is an early-stage project; only the `main` branch is supported.
