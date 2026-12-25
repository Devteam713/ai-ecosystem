---
name: data-analysis
description: Analyze data and money numbers with reconciled, labeled results. Use for reports, trading/paper-desk results, budgets, metrics, and any number a decision depends on.
---

# Data Analysis

## Workflow
1. Define the question, the population, and the time window before touching data.
2. Check the source: coverage, freshness, missing/duplicated rows, timezone, currency, and units. An empty result proves nothing until the right account/source was actually queried.
3. Reconcile totals two ways when money is involved (e.g. sum of parts vs reported total). Investigate any gap; never force it to balance.
4. Label every number for what it measures: realized vs unrealized, paper vs live, gross vs net of fees/slippage, estimate vs verified.
5. Show the work: query/filter, row count, and the few rows that drive the conclusion.

## Rules
- Never invent data, fill gaps silently, or present a simulation/paper result as real money or real users.
- Profit is never promised or projected as guaranteed. Report mechanical rules (caps, stops, exits) and observed results separately.
- Distinguish correlation from causation; name confounders and sample size. Small samples get stated as small.
- Outliers are investigated, not deleted to make the chart cleaner.
- Round only at presentation; keep full precision in calculations and say so.

## LangChain wiring
Tools: `query_data` (read-only, parameterized, row cap), `compute` (sandboxed Python, no network). Return structured results (JSON) plus a short narrative. Trace the query and row counts in LangSmith; keep raw PII/financial rows out of traces.
