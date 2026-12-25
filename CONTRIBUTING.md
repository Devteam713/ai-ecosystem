# Contributing

Thanks for your interest. This repository is Erik Gordon's (Devteam713)
105-agent fleet plus its orchestration core. Contributions are welcome
when they keep the fleet's boundaries intact.

## Ground rules (non-negotiable)

- **Defensive only.** Security work is detection, triage, hardening,
  adversary-emulation *planning*, and detection validation against
  authorized targets. No exploit code, payloads, credential attacks,
  malware, evasion tooling, or third-party scanning — in code, tests, or
  docs.
- **Paper-only trading.** No live orders, no exchange keys, no profit
  promises.
- **Approval gates stay.** Nothing sends, posts, books, submits, or moves
  money without an explicit human approver.
- **Honest data.** Demo/sample data is labeled synthetic. Missing data is
  `unavailable`, never invented. No agent claims a live connection it
  does not have.
- **No secrets.** Never commit keys, tokens, passwords, or personal data.
  `.env.example` placeholders only. If a credential is exposed, rotate it
  first, then purge — and tell the owner privately (see
  [`SECURITY.md`](SECURITY.md)).

## Adding or changing an agent

Fleet layout: `agents/<name>-agent/` containing

- the agent package (Python 3.12, standard library only),
- CLI with JSON output and clean usage errors (exit 0/2, no tracebacks),
- `tests/` (unittest, synthetic fixtures only),
- `README.md` (purpose, commands, honest limits, gate to real use),
- `AGENT.md` (what it is supposed to do, must-never-do, handoffs,
  data-source status),
- `SYSTEM_PROMPT.md`, `LEARNING.md`, and `learning.py` wiring,
- `LICENSE` (MIT).

Then update [`agents/AGENTS_INDEX.md`](agents/AGENTS_INDEX.md) and
[`agents/ORG_CHART.md`](agents/ORG_CHART.md) so counts stay exact, and
run the sandbox battery for the agent (see
[`sandbox/README.md`](sandbox/README.md)).

## Development

```bash
python3 -m pytest -q                                  # repo root
cd agents/<name>-agent && python3 -m unittest discover -s tests
```

Note: CI is currently red because the default workflow tests Python
3.9–3.11 against a 3.12+ codebase (see README "CI status"). Local test
results are the current source of truth; do not claim CI green without a
green run.

## Pull requests

- One logical change per PR; describe what changed and how it was tested.
- Include test output for touched agents.
- Docs counts (fleet size, departments, teams, data labels) must match
  the index/org chart/feed — update them in the same PR.
- By contributing, you agree your contribution is licensed under the
  repository's [MIT License](LICENSE).

## Code of conduct

See [`CODE_OF_CONDUCT.md`](CODE_OF_CONDUCT.md).
