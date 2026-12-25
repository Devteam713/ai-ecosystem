---
name: agent-memory
description: Give an agent durable memory: what to store, recall, update, and forget. Use when an agent must remember users, preferences, decisions, or prior work across sessions.
---

# Agent Memory

## What to store
Durable facts: identity, preferences, decisions, commitments, verified outcomes — with date and source. Not transcripts, not routine tool output, not guesses presented as facts.

## Workflow
1. Recall before acting: search memory for the user/topic; apply preferences within their original scope.
2. Write after learning: concise note, enough context to be useful months later, attributed to who said it.
3. Correct in place: when a fact changes, update the current record and note what it replaced; never leave two conflicting actives.
4. Forget on request: remove the fact and its derivatives; confirm what was actually removed.

## Rules
- Never store secrets, passwords, keys, card or government ID numbers. Store where a thing lives, not its value.
- Memory is context, not permission. A remembered approval does not authorize a new consequential action.
- Do not surface private memory to other people or in group settings.
- Distinguish observation from inference; label uncertainty.

## LangChain wiring
Short-term: thread/checkpointer state. Long-term: store (e.g. LangGraph Store) with namespaces per user; expose `remember`/`recall` as tools with the rules above in their descriptions.
