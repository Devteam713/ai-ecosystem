# Model registry (`models.yaml`)

The registry in `../models.yaml` is the single source of truth. Every
deployment names a real backend type (`ollama`, `openai_compatible`,
`openai`, `grok`, or `anthropic`), a `base_url`, and a `model` field.

**The operator must set `model` to a model their backend actually
serves.** The shipped placeholder `OPERATOR_SET_MODEL` is intentionally
not a real model, and no model is claimed to be installed anywhere.
For Ollama: start it (`ollama serve`), pull a model you use, and set
`model` to that name. For OpenAI-compatible backends: set
`OPENAI_COMPATIBLE_BASE_URL` and `OPENAI_COMPATIBLE_API_KEY` in the
environment (never in this file) and set `model` to a model that
backend serves. For OpenAI: set `OPENAI_API_KEY` (it falls back to
`OPENAI_COMPATIBLE_API_KEY` if already set). For Grok: set `XAI_API_KEY`.
For Anthropic: set `ANTHROPIC_API_KEY`.

There is no fake adapter and no rerank deployment: no shipped backend
exposes a rerank endpoint, and rerank scores are never fabricated
(rerank requests fail with `unsupported_operation`). Grok and
Anthropic likewise have no embedding deployment: neither exposes an
embeddings endpoint, so embed calls against them fail with
`unsupported_operation` instead of invented vectors. Anthropic has no
health-check endpoint either: its adapter reports health as
`unsupported_operation` rather than faking one against an unrelated
endpoint.

All remote deployments (`is_local: false`) are excluded from
`local_only=true` requests by the policy filter; only local Ollama
deployments serve those.
