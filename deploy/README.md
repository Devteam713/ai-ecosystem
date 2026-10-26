# Deploy

This repo is local-development only. There is no production deployment
target, no CI deploy step, and no publishing step.

- Run tests: `python3 -m unittest discover -s tests -t .` (from the repo root).
- Run the demo CLI: `python3 -m apps.cli.main demo` (requires a real
  backend; with none reachable it fails cleanly with
  `adapter_not_configured` and instructions).
- Optional local backend: `docker compose up -d ollama` (see `compose.yaml`).
  The gateway can then use the `local-ollama-*` deployments once their
  `model` fields are set to models the Ollama server actually serves;
  live behavior against it is untested from the build environment.

Do not point the shipped configs at a production backend, and do
not commit a real `.env` file (`.env` is git-ignored).
