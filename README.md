# ai-ecosystem

A local Python monorepo (Python 3.12, **standard library only**, no pip
dependencies) for running AI agents through a policy-gated model
gateway, with persistent task/workflow state, a live dashboard, and a
small real training/evaluation loop. Tests run with plain unittest:

```bash
cd ai-ecosystem
python3 -m unittest discover -s tests -t .
```

## What is real

| Component | Status |
|---|---|
| `core/model_gateway/` | **Real.** Header validation, policy, routing, scheduling, recovery budgets, response validation, telemetry, heuristic input screening, and real HTTP adapters (Ollama, OpenAI-compatible, OpenAI, Grok, Anthropic). No fake adapter exists in the product package. No vendor SDKs are used — the provider adapters speak the providers' HTTP APIs directly with `urllib`, keeping the repo stdlib-only. See `docs/gateway.md`. |
| `core/store/` | **Real.** Shared on-disk JSON/JSONL store (`data/`, gitignored) for tasks, workflows, events, and telemetry, used by the API and the dashboard. |
| `core/orchestrator/` | **Real.** Sequential steps, conditional branches on prior outputs, approval gates, failure jumps to recovery steps, opt-in pause on screened-flagged steps, and serializable state. |
| `apps/api/` | **Real.** Task submission + status backed by the gateway and the shared store. Screen-flagged tasks are held as `awaiting_review` until released or rejected. |
| `apps/cli/` | **Real.** CLI (submit / status / demo) over the shared store and the real registry. With no backend reachable it fails cleanly with `adapter_not_configured` and instructions — never fabricated output. |
| `apps/dashboard/` | **Real.** Stdlib `http.server` app rendering live tasks, workflows, events, and telemetry from the shared store, with working approve/reject actions. An empty store renders empty. |
| `agents/` (knowledge, builder, analyst) | **Real.** Knowledge = retrieval + gateway; builder = gateway + real unified-diff patch proposer; analyst = gateway analysis. All call the real gateway service. |
| `tools/` | Registry and root-confined workspace reader; patch proposer produces real unified diffs and can apply them to text in memory (it never writes files); sandbox runner is a **dry-run planner only and never executes anything** (see the exception below). |
| `knowledge/` | **Real.** Ingestion / keyword retrieval over stored items / provenance records, persisted to disk. Retrieval scores stored chunks; nothing is canned. |
| `memory/` | **Real.** Session and project stores persisted to disk; retention expiry actually deletes expired records from disk (tested). |
| `model_lab/` | **Real, small-scale.** A pure-Python Naive Bayes text classifier trained on a real local dataset file, saved as a real artifact via the registry, evaluated on held-out data with real accuracy/precision/recall. This is **not LLM training** — see `model_lab/README.md`. |

## What still requires a live backend

Everything in the product path is wired to real backends, but a model
call needs a backend to exist. The shipped registry names real backend
types (`ollama`, `openai_compatible`, `openai`, `grok`, `anthropic`)
with a `model` field the operator must set to a model their backend
actually serves — the placeholder value `OPERATOR_SET_MODEL` is
intentionally not a real model, and no model is claimed to be installed
anywhere. To run a real call:

1. Start local Ollama (`ollama serve`), pull a model you use
   (`ollama pull <model>`), and set the `model` field in
   `configs/models.yaml` to that model; **or**
2. Set `OPENAI_COMPATIBLE_BASE_URL` and `OPENAI_COMPATIBLE_API_KEY` in
   the environment and set the remote deployment's `model` field to a
   model that backend serves; **or**
3. Set a provider key in the environment — `OPENAI_API_KEY` (OpenAI),
   `XAI_API_KEY` (Grok), or `ANTHROPIC_API_KEY` (Claude) — and set the
   matching remote deployment's `model` field to a model that provider
   serves. Grok and Anthropic expose no embeddings endpoint, and
   Anthropic exposes no models-list endpoint; those operations fail
   with `unsupported_operation` rather than fabricated results.

Live-backend behavior against a real Ollama/OpenAI-compatible/OpenAI/
Grok/Anthropic server is **UNTESTED from this build environment** (no
backend was reachable here); adapter behavior is verified against
local protocol test servers under `tests/` that speak the real
protocols. That verification is reported as what it is —
protocol-level, not a live-backend proof.

## Sandbox exception (stated plainly, not hidden)

`tools/sandbox_runner.py` stays **dry-run plan-only with no subprocess
execution of untrusted code**. Executing agent-proposed code is itself
the attack vector this system defends against, and real isolation would
need working container isolation, which is unavailable here. The
runner's real function is explicit and honest: it produces a verified
execution plan plus an allowlist-checked command a human can run, and
its `execute()` still raises. See `docs/safety.md`. This is the one
place where "real execution" was impossible, and it is documented
rather than worked around.

## Headers do not grant authorization

Agent Request Headers are validated for **shape only** (see
`core/model_gateway/contracts.py`). Authorization lives in `policy.py`.
In particular:

- `local_only=true` **adds** a local-only restriction; `local_only=false`
  does **not** authorize remote execution.
- `persist_content=false` **prohibits** gateway persistence of prompt/response
  content; `persist_content=true` is still subject to policy. Telemetry in
  this repo records metadata only, never prompt or response content.
  Task records persist metadata always and content only when
  `persist_content` is true.

## Configs and the YAML subset

Configs live in `configs/` (`models.yaml`, `routing.yaml`,
`gateway_policy.yaml`, plus per-agent / workflow / permission examples).
Because the standard library has no YAML parser, this repo ships a minimal
YAML-subset reader (`core/model_gateway/yaml_subset.py`). All shipped
configs stay inside that subset; the subset is documented in
`docs/yaml-subset.md`. Do not add YAML features (anchors, multi-line
strings, flow mappings) to shipped configs without extending the reader
and its tests.

## Safety

- No real API keys, tokens, or credentials anywhere in this repo.
  `.env.example` contains placeholders only. The provider adapters
  read their keys from environment variables only
  (`OPENAI_COMPATIBLE_API_KEY`, `OPENAI_API_KEY`, `XAI_API_KEY`,
  `ANTHROPIC_API_KEY`), never from code, and never log them.
- `tools/sandbox_runner.py` never executes code. It returns a plan.
- `tools/workspace_reader.py` refuses any path outside its configured root.
- Tests use local protocol test servers under `tests/` only; adversarial
  tests assert rejection only and never execute injected instructions.
- Input screening is heuristic (see `docs/architecture.md`): it flags,
  never blocks by itself, and is not claimed as a perfect detector.

## Quickstart (requires a real backend — see above)

```bash
python3 -m apps.cli.main demo
python3 -m apps.cli.main submit --task-type extract --message "Project Atlas."
python3 -m apps.cli.main status --task-id <id-from-submit>
python3 -m apps.dashboard.server --port 8000
```

With no backend reachable, `demo` prints backend setup instructions
and exits nonzero. See `docs/architecture.md` for the full layout.

---

## Positioning: Sentenial-X Cyber Security Defense Systems LLC

> **This section is positioning and mission language only.** It states
> what Sentenial-X is built to do and what it aims at. It is NOT a test
> result, benchmark, or measured claim about this codebase — nothing in
> this section describes measured performance, and it is kept separate
> from the test results and measured-metrics sections above and in
> `model_lab/`. Any claim about what this system actually detects or
> stops must come from measured evaluation, not from this section.

**Sentenial-X Cyber Security Defense Systems LLC — Autonomous AI-Driven
Cyber Defense & Threat Elimination.**

**Executive Overview.** Sentenial-X is an advanced AI-powered cyber
defense platform engineered to predict, detect, counteract, and
eliminate cyber threats before they execute. Unlike traditional security
solutions that react after compromise, Sentenial-X operates
preemptively, continuously learning and adapting to every exploit,
malware strain, trojan, ransomware variant, and attack methodology it
encounters. Sentenial-X does not just defend systems. It hunts threats,
understands them, and destroys them.

**Core Philosophy.** Defense must think like the attacker, move faster
than the attacker, and adapt in real time, through autonomous learning,
behavioral intelligence, offensive security simulation, and continuous
adaptation without manual rule updates.

**Defensive Capabilities.** Continuous, autonomous defense across
systems, networks, and applications — real-time behavioral analysis,
zero-day exploit detection, malware/trojan/ransomware prevention,
anomaly-based intrusion detection, privilege escalation monitoring,
lateral movement detection, command-and-control (C2) disruption. On
detection it can isolate affected processes or systems, quarantine
malicious code, block attack vectors dynamically, and apply adaptive
countermeasures in real time. Every attempted attack strengthens future
defenses.

**Offensive Security & Threat Hunting (ethical & controlled).**
Actively hunts threats by simulating real-world attacker behavior,
mapping exploit chains before adversaries do, identifying weaknesses in
systems and configurations, stress-testing defenses continuously, and
predicting how exploits could evolve, so organizations fix
vulnerabilities before they are weaponized.

**Autonomous AI Learning Engine.** Self-improving, operating
continuously — ingests global threat intelligence, analyzes live system
and network telemetry, correlates new attacks with historical patterns,
learns from failed and successful attack attempts, evolves detection
logic automatically. No static rules. No delayed updates. No dependency
on manual tuning.

**Threat Coverage.** Malware & polymorphic malware, trojans &
backdoors, ransomware & extortionware, rootkits, zero-day exploits,
supply-chain attacks, fileless attacks, insider threats, AI-generated
attack payloads. If it behaves maliciously, Sentenial-X hunts it.

**Architecture Overview.** Modular, scalable; cloud, on-prem, and
hybrid compatible; lightweight agents with centralized intelligence;
encrypted telemetry and command channels; fail-secure and
tamper-resistant design; designed for high-availability environments.
Built for enterprises, critical infrastructure, financial systems,
government & defense environments, blockchain & Web3 platforms.

**Use Cases.** Enterprise cyber defense, critical infrastructure
protection, financial systems security, Web3 & blockchain threat
protection, AI system hardening, zero-trust environments, SOC
augmentation & automation.

**Competitive Advantage.** Traditional Security vs Sentenial-X —
Reactive vs Predictive; Signature-based vs Behavior-based; Manual
updates vs Autonomous learning; Alert-driven vs Action-driven;
Post-breach response vs Pre-attack prevention.

**Mission Statement.** Sentenial-X exists to end reactive cybersecurity
— anticipate attacks, neutralize threats, eliminate adversarial
advantage, protect systems before damage occurs. Sentenial-X doesn't
wait for attacks. It sees them coming. It adapts. It destroys them.

**One-Liner.** Sentenial-X is an autonomous AI cyber defense system
that hunts, predicts, and eliminates cyber threats before they execute.

**Short version.** Sentenial-X is an AI-driven cybersecurity defense
platform with adaptive defensive and offensive learning capabilities.
It continuously analyzes system and network behavior to detect,
predict, and neutralize exploits, malware, trojans, and zero-day
attacks before they can execute or propagate.
