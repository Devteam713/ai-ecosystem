# Model registry (`models.yaml`)

The registry in `../models.yaml` is the single source of truth. Every
deployment names a real backend type (`ollama` or `openai_compatible`),
a `base_url`, and a `model` field.

**The operator must set `model` to a model their backend actually
serves.** The shipped placeholder `OPERATOR_SET_MODEL` is intentionally
not a real model, and no model is claimed to be installed anywhere.
For Ollama: start it (`ollama serve`), pull a model you use, and set
`model` to that name. For OpenAI-compatible backends: set
`OPENAI_COMPATIBLE_BASE_URL` and `OPENAI_COMPATIBLE_API_KEY` in the
environment (never in this file) and set `model` to a model that
backend serves.

There is no fake adapter and no rerank deployment: neither shipped
backend exposes a rerank endpoint, and rerank scores are never
fabricated (rerank requests fail with `unsupported_operation`).
