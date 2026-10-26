SX-01	Live telemetry and evidence pipeline	Sentenial-X Core	In progress	High	P0	Verify ingestion, persistence, and API behavior with real events.
SX-02	Alethia semantic survivability integration	Alethia / LES	Up next	High	P0	Connect trust vectors, entropy measurements, and policy decisions to the Core pipeline.
SX-03	Prometheus and Grafana monitoring	Sentenial-X Core	Up next	High	P1	Expose drift and entropy metrics, configure dashboards, and validate alerts.
SX-04	Automated test and security gates	Sentenial-X Core	Backlog	High	P1	Add CI tests, dependency checks, and a reproducible security validation run.
SX-05	X-Vector Pro adversarial validation	X-Vector Pro	Backlog	Medium	P1	Build controlled attack simulations with evidence capture and reversible test actions.
SX-06	FastAPI and React operational dashboard	Sentenial-X Core	In progress	Medium	P1	Wire dashboard views to live API data and clearly distinguish real data from test data.
SX-07	Docker and deployment hardening	Platform	Backlog	Medium	P1	Verify reproducible builds, secrets handling, health checks, and deployment rollback.
SX-08	Sentenial-X Edge observer node	Sentenial-X Edge	Backlog	Low	P2	Define lightweight event forwarding and trust/identity binding.ai-ecosystem/
├── .env.example                # Placeholder env vars only, no real values
├── .gitignore                  # Ignores caches, task store, local env files
├── README.md                   # Entry point, how to run, what is stub vs working
├── compose.yaml                # Local-only Ollama service, optional, unused by tests
├── pyproject.toml              # Package metadata, standard library only
│
├── apps/
│   ├── __init__.py
│   ├── api/
│   │   ├── README.md           # API notes
│   │   ├── __init__.py
│   │   └── app.py              # In-memory task submission + status, backed by gateway
│   ├── cli/
│   │   ├── README.md           # CLI notes
│   │   ├── __init__.py
│   │   └── main.py             # submit / status / demo commands
│   └── dashboard/
│       ├── README.md           # Dashboard notes (static sketch, no live data)
│       └── index.html          # Static tasks / approvals / traces page sketch
│
├── core/
│   ├── __init__.py
│   ├── orchestrator/           # Workflow state and scheduling
│   │   ├── README.md           # Orchestrator notes (linear-only)
│   │   ├── __init__.py
│   │   └── workflow.py         # Linear workflow steps with approval gates
│   ├── model_gateway/          # Model backend adapters
│   │   ├── __init__.py
│   │   ├── service.py          # Main inference entry: validate -> policy -> route -> schedule -> adapter -> validate -> telemetry
│   │   ├── contracts.py        # Agent Request Headers validation, all rules + conditionals
│   │   ├── registry.py         # Model + deployment registry, loaded from models.yaml
│   │   ├── policy.py           # Eligibility, allowlists, budgets, local-only restriction
│   │   ├── routing.py          # Task-to-group selection by strategy + preferred group
│   │   ├── scheduler.py        # Queues, per-deployment limits, least-loaded / round-robin
│   │   ├── recovery.py         # Retry / failover / escalation, capped by max attempts
│   │   ├── validation.py       # Response schema + tool-call shape checks
│   │   ├── telemetry.py        # Routing decisions + timings, metadata only, no content
│   │   ├── yaml_subset.py      # Minimal YAML reader for the shipped configs
│   │   └── adapters/
│   │       ├── __init__.py
│   │       ├── base.py         # Adapter interface: generate / embed / rerank, capabilities
│   │       ├── fake.py         # Deterministic fake adapter for tests + demo, labeled fake
│   │       ├── ollama.py       # Ollama adapter over local HTTP, no API key
│   │       └── openai_compatible.py  # OpenAI-compatible adapter, key from env only
│   ├── contracts/              # Shared request/result schemas
│   │   ├── __init__.py
│   │   └── schemas.py          # Shared request + result dataclasses
│   ├── policy/                 # Authorization and budgets
│   │   ├── __init__.py
│   │   └── policy.py           # Shared policy, re-exports gateway policy
│   └── events/                 # Task lifecycle events
│       ├── __init__.py
│       └── events.py           # Lifecycle event types + in-memory emitter
│
├── agents/
│   ├── __init__.py
│   ├── _common.py              # Shared request builder so agents don't triplicate headers
│   ├── knowledge/
│   │   ├── __init__.py
│   │   └── agent.py            # Thin wrapper: knowledge tasks via the gateway
│   ├── builder/
│   │   ├── __init__.py
│   │   └── agent.py            # Thin wrapper: build / code tasks via the gateway
│   └── analyst/
│       ├── __init__.py
│       └── agent.py            # Thin wrapper: analysis tasks via the gateway
│
├── tools/
│   ├── __init__.py
│   ├── README.md               # Tool safety notes
│   ├── registry/
│   │   ├── __init__.py
│   │   └── registry.py         # Tool registry
│   ├── workspace_reader/
│   │   ├── __init__.py
│   │   └── reader.py           # Reads files under a configured root only, refuses outside paths
│   ├── patch_proposer/
│   │   ├── __init__.py
│   │   └── proposer.py         # Builds patch proposals
│   └── sandbox_runner/
│       ├── __init__.py
│       └── runner.py           # Dry-run planner only; execute() always raises, no subprocess
│
├── knowledge/
│   ├── __init__.py
│   ├── ingestion/
│   │   ├── __init__.py
│   │   └── ingest.py           # Ingests documents with source tracking
│   ├── retrieval/
│   │   ├── __init__.py
│   │   └── retrieve.py         # Retrieves stored items
│   └── provenance/
│       ├── __init__.py
│       └── provenance.py       # Records where each item came from
│
├── memory/
│   ├── __init__.py
│   ├── sessions/
│   │   ├── __init__.py
│   │   └── sessions.py         # Session records
│   ├── projects/
│   │   ├── __init__.py
│   │   └── projects.py         # Project records
│   └── retention/
│       ├── __init__.py
│       └── retention.py        # Expiry / cleanup per retention policy
│
├── model_lab/
│   ├── __init__.py
│   ├── README.md               # Model lab notes (training is plan-only)
│   ├── datasets/
│   │   ├── __init__.py
│   │   └── datasets.py         # Dataset helpers
│   ├── training/
│   │   ├── __init__.py
│   │   └── training.py         # Training plan interface only, no training runs
│   ├── evaluation/
│   │   ├── __init__.py
│   │   └── evaluation.py       # Evaluation helpers
│   └── registry/
│       ├── __init__.py
│       └── registry.py         # Model artifact registry
│
├── configs/
│   ├── models.yaml             # Model + deployment registry data
│   ├── routing.yaml            # Strategy + group routing data
│   ├── gateway_policy.yaml     # Budgets + allowlists for the gateway
│   ├── models/
│   │   └── README.md           # Config notes
│   ├── agents/
│   │   ├── knowledge.yaml      # Knowledge agent config
│   │   ├── builder.yaml        # Builder agent config
│   │   └── analyst.yaml        # Analyst agent config
│   ├── workflows/
│   │   └── example.yaml        # Example workflow definition
│   └── permissions/
│       └── example.yaml        # Example permission set
│
├── tests/
│   ├── __init__.py
│   ├── gateway/                # The six required gateway suites (39 tests)
│   │   ├── __init__.py         # Discovery marker (without it, discovery skips this folder)
│   │   ├── test_policy_boundaries.py    # Allowlist, budget, local-only edges
│   │   ├── test_capability_filtering.py # Capability vs group filtering
│   │   ├── test_context_limits.py       # Context / token limits
│   │   ├── test_recovery_budget.py      # Attempt budget never exceeded
│   │   ├── test_queue_limits.py         # Per-deployment queue caps
│   │   └── test_response_validation.py  # Schema + tool-call shape checks
│   ├── unit/
│   │   ├── __init__.py
│   │   ├── test_contracts.py           # Header + schema unit tests
│   │   ├── test_orchestrator_memory.py # Orchestrator + memory unit tests
│   │   ├── test_safety_tools.py        # Sandbox / reader safety tests
│   │   └── test_yaml_reader.py         # YAML subset parser tests
│   ├── integration/
│   │   ├── __init__.py
│   │   └── test_api_gateway.py         # Submit -> gateway -> status
│   ├── end_to_end/
│   │   ├── __init__.py
│   │   └── test_demo_flow.py           # Example request, agents, two-step workflow
│   └── adversarial/
│       ├── __init__.py
│       └── test_adversarial_inputs.py  # Rejection-only cases, nothing executed
│
├── deploy/
│   └── README.md               # Local-dev deploy notes only, nothing deployed
│
└── docs/
    ├── architecture.md         # System overview
    ├── gateway.md              # Gateway contract documentation
    ├── safety.md               # Safety rules: sandbox, reader, secrets
    └── yaml-subset.md          # Exactly which YAML the reader supports
    
