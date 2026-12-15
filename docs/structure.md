# Structure map

Canonical layout (2026-12-14). The repo matches the target tree and
extends it ("plus more"); extras are real modules with tests, not stubs.

Target tree coverage: `.env.example`, `.gitignore`, `README.md`,
`compose.yaml`, `pyproject.toml`, `apps/{api,cli,dashboard}`,
`core/{orchestrator,model_gateway,contracts,policy,events}`,
`agents/{knowledge,builder,analyst}` (+`_common.py`),
`tools/{registry,workspace_reader,patch_proposer,sandbox_runner}`,
`knowledge/{ingestion,retrieval,provenance}`,
`memory/{sessions,projects,retention}`,
`model_lab/{datasets,training,evaluation,registry}`, `configs/`,
`tests/{gateway,unit,integration,end_to_end,adversarial}`, `deploy/`,
`docs/{architecture,gateway,safety,yaml-subset}.md` — all present.

Deliberate deviations:
- `core/model_gateway/adapters/fake.py` does **not** exist. The product
  package ships real adapters only (ollama, openai_compatible, anthropic,
  grok); `tests/gateway/test_no_fake.py` enforces this. Tests use local
  protocol servers (`tests/helpers/servers.py`) instead of a fake adapter.
- `apps/dashboard/` is a real stdlib server (`server.py`) rendering live
  store data, plus `index.html` static shell linking its endpoints.

Extras beyond the target tree: `agents/cyber/`, `apps/chat/`,
`core/{alethia,edge,metrics,store}`, `core/health.py`, `Dockerfile`,
`compose.app.yaml`, `deploy/{grafana,prometheus}`, rollback scripts,
`tools/{import_scan,secrets_scan}.py`, extra docs and test suites
(`tests/{chat,cyber,helpers}`).
