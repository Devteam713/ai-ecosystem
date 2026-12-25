# AI Ecosystem — 105-Agent Fleet

**A supervised fleet of 105 learning-wired AI agents** organized like a
company — 8 departments, 10 teams — plus a controlled sandbox that tests
every agent, a public live-data feed, and a policy-governed orchestration
core. Built and operated by Erik Gordon (Devteam713).

> Security that thinks ahead. Detect intent. Neutralize risk.

## Live

- **Fleet dashboard:** the Agent Fleet Live Dashboard 🌌 streams recorded
  agent steps, team health, and per-agent detail (how each agent works,
  thinks, defends, and reacts). It polls the public feed below.
- **Public live feed:**
  [`sandbox/fleet-live.json`](sandbox/fleet-live.json) — raw:
  <https://raw.githubusercontent.com/Devteam713/ai-ecosystem/main/sandbox/fleet-live.json>
  Regenerated after each daily training/supervision cycle. Private values
  (balances, subjects, personal data) are withheld; missing data is
  reported as `unavailable`, never invented.

## The fleet

105 agents under [`agents/`](agents/), each with an
[`AGENT.md`](agents/README.md) job file stating **what it is supposed to
do**, what it must never do, and when it hands off. Full roster:
[`agents/AGENTS_INDEX.md`](agents/AGENTS_INDEX.md) · structure:
[`agents/ORG_CHART.md`](agents/ORG_CHART.md).

| Department | Agents | Teams |
|---|---:|---|
| Executive Office | 4 | — |
| Finance | 10 | — |
| Trading Desk | 11 | Trading Research |
| Revenue | 19 | Growth, Content & Media |
| Operations | 6 | — |
| Technology | 21 | Product Launch, Infrastructure, Tech Outage |
| Legal, Risk & Security | 22 | Red, Blue, Investigation |
| Knowledge & Development | 12 | Personal Life |
| **Total** | **105** | **10 teams** |

Every agent: Python standard library only, CLI with JSON output,
LangChain tools, a `SYSTEM_PROMPT.md`, unit tests, and learning wiring
(`learning.py` + `LEARNING.md`). Four legacy modules
(`agents/analyst/`, `builder/`, `cyber/`, `knowledge/`) predate the fleet
and are not counted in the 105.

### Honest data labels

As of the 2026-12-25 live-connectors audit:

- **27 agents live-connected** — real data through authorized connectors
  or public APIs (read-only).
- **29 gated** — waiting on an owner connection or approval.
- **49 supplied-data only** — they analyze files you give them.

Bundled demo data is synthetic and labeled. No agent claims a live
connection it does not have; the feed labels every agent
`live | gated | supplied | unavailable` with its last live run.

### Boundaries (enforced, tested)

- **Security agents are defensive / authorized-target only:** detection,
  triage, hardening, adversary-emulation *planning*, and detection
  validation against the owner's own assets, registered targets, or
  published bug-bounty scope. No exploit execution, payloads, credential
  attacks, malware, or third-party scanning.
- **Trading agents are paper-only.** No live orders, no profit promises.
- **No agent sends, posts, books, submits, or moves money** without an
  explicit human approval gate (`sent:false`, `booked:false`, …).
- **Secrets never live in this repo.** `.env.example` holds placeholders
  only; real values come from the environment or a secrets manager.
- Missing data fails closed as `unavailable` — never fabricated.

See [`SECURITY.md`](SECURITY.md).

## Sandbox, training, and supervision

[`sandbox/`](sandbox/) tests the whole fleet in isolation (throwaway
copies, scrubbed environment, resource limits): normal demos, malformed
input, missing data, secret-shaped input, and department defense packs.
Latest full run (2026-12-24): **105 agents · 970 scenarios · 925 pass ·
0 fail · 45 not applicable**, plus 1,434 agent unit tests passing in
isolation. Per-agent behavior reports live in `sandbox/reports/agents/`.

A daily training/supervision cycle re-runs a rotating scenario shard
(prior failures always retested), records outcomes as experience/feedback
per agent, extracts lessons, applies bounded adaptation with an audit
trail, checks drift, and reschedules curriculum — honest
**feedback-driven adaptation, not ML training**. A weekly cycle runs the
full battery and fixes one genuine gap. The Supervisor and Chief of
Staff agents report fleet health across all teams.

## Quickstart

Python 3.12+. Agents are stdlib-only; no install step for the fleet.

```bash
git clone https://github.com/Devteam713/ai-ecosystem.git
cd ai-ecosystem

# Run one agent's demo (synthetic data, labeled)
cd agents/seo-agent && python3 -m seoagent demo   # see its README/AGENT.md

# Run one agent's tests
python3 -m unittest discover -s tests

# Fleet tests from the repo root
python3 -m pytest -q
```

Each agent's `README.md` and `AGENT.md` document its exact commands,
inputs, and gates. Start with
[`agents/AGENTS_INDEX.md`](agents/AGENTS_INDEX.md) to find one.

## Orchestration core

Under the fleet sits an early-stage, policy-governed orchestration
platform (`core/`, `apps/`, `tools/`, `knowledge/`, `memory/`,
`model_lab/`): task contracts, a model gateway with policy enforcement
(budgets, allowlists, local-only), routing/scheduling, approval gates,
screening, and lifecycle telemetry. It is a documented architectural
prototype — validate behavior with its tests before treating any part as
production-safe. Design docs: [`docs/`](docs/README.md).

```text
Client → CLI/API → Contracts → Policy → Model Gateway → Adapter
                                              │              │
                                         Screening     Response validation
                                              └──── Telemetry / evidence
```

## CI status

CI is currently **red**: the default GitHub workflow still tests Python
3.9–3.11 while the project requires 3.12+. The corrected workflow
(Python 3.12) is prepared and lands via the repository settings UI; no
passing badge is shown until a green run actually exists. Local test
results above are from the sandbox battery, not CI.

## Contributing

See [`CONTRIBUTING.md`](CONTRIBUTING.md) and
[`CODE_OF_CONDUCT.md`](CODE_OF_CONDUCT.md). New agents follow the fleet
layout (`agents/<name>-agent/` with CLI, tests, `SYSTEM_PROMPT.md`,
`AGENT.md`, learning wiring) and must keep the boundaries above.

## Changelog

See [`CHANGELOG.md`](CHANGELOG.md).

## License

[MIT](LICENSE) © 2026 Sentenial-X Cyber Security Defense Systems LLC.
