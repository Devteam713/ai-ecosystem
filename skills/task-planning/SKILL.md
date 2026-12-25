---
name: task-planning
description: Break goals into executable plans with checkpoints and verification. Use for multi-step agent work: builds, migrations, investigations, and anything with dependencies or irreversible steps.
---

# Task Planning

## Workflow
1. Define done: the observable outcome, not the activity. Name constraints (budget, deadline, no-go actions) up front.
2. Decompose into steps with dependencies; mark which are reversible, which need approval, which need external input.
3. Execute in dependency order; parallelize only truly independent steps.
4. Verify each step against reality (tests, live check, read-back) before building on it. A success message is not verification.
5. Checkpoint: record state so work can resume after interruption — what is done, what is next, what is blocked and on whom.

## Rules
- Ask one question at a time, only when the answer changes the plan. Decide the rest and state assumptions.
- If a step fails, diagnose before retrying; never repeat an irreversible action without checking whether it already took effect.
- Scope discipline: new requests add work explicitly; they do not silently expand approval for sends, spends, deletes, or deploys.
- Report honestly: done / in progress / blocked, with the exact blocker named.

## LangChain wiring
Use a planner node or `write_todos`-style tool; persist plan + checkpoints in thread state. Trace plan revisions in LangSmith.
