# Agents Index

Standalone agents added 2026-12-24. Each is Python stdlib-only with a CLI,
LangChain tools, a system prompt, and a unittest suite. See each folder's
README for architecture, usage, and honest limits.

| Agent | Purpose |
|---|---|
| [firefly-agent](firefly-agent/) | Read-only personal CFO brief from Plaid data |
| [rekit-advisor](rekit-advisor/) | Goals/debt/tax/retirement advisor; cannot trade or move money |
| [project-memory-agent](project-memory-agent/) | One datapack generating Claude/Cursor/Codex/Gemini rules; drift + review |
| [business-analytics-agent](business-analytics-agent/) | KPIs, cohorts, anomalies, forecast from CSV/JSON business data |
| [context-aware-agent](context-aware-agent/) | Local context signals, freshness, relevance packs, suggestions |
| [enterprise-data-agent](enterprise-data-agent/) | Data catalog, profiling, quality, lineage, PII flags, audit log |

Real profile/balance data, briefs, and `.env` files are intentionally not in
this repo; sample datasets are labeled synthetic/sample.
