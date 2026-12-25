---
name: project-memory
description: Use Erik's Project Memory Agent — one datapack generating every coding tool's rules files, retrieval with explicit gaps, drift sync, lifecycle gates. Use for project standards/ADRs/lessons across Claude Code, Cursor, Codex, Gemini.
---

# Project Memory

Agent: `~/workspace/project-memory-agent`, repos erikg713/project-memory-agent + ai-ecosystem `agents/project-memory-agent/`. Vendor-neutral; never Meko/Alfred branding or hackathon submission.

## Core model
One datapack (standards, ADRs, lessons, conventions — cited records) generates CLAUDE.md, .cursor/rules/project-memory.mdc, AGENTS.md, GEMINI.md. Drift checker + `pmemory sync [--watch]` regenerates drifted files.

## Commands that matter
- `pmemory capture lesson|decision|standard|convention --agent --session` — session capture with provenance; syncs to all tools (learn once, apply everywhere)
- Retrieval: hybrid TF-IDF+BM25+recency+authority, query expansion, score breakdown; explicit gaps (`pmemory gaps`), recall eval (`pmemory eval`), budget advisor (`pmemory advise`)
- `pmemory cost` — naive vs packed tokens, savings labeled estimate
- Review agent: pattern specs, waivers, AST checks (verify=False/eval/exec/bare except/shell=True/hardcoded secrets)
- Lifecycle: design → context pack → code → review → merge gate (`allowed:false` until review recorded clean)
- Bundle export/import checksummed, secret scan both ends; `verify-local` proves zero external services

## Rules
- Chromebook: no torch — TF-IDF/sklearn/ONNX/API embeddings only.
- Seed datapacks from cited real records; no secrets; genericize before public push.
- Pushing generated rules into a project repo is Erik's call; stage first.
