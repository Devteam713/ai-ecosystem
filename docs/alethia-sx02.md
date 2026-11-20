# SX-02 — Alethia semantic survivability integration

**Status:** Implemented (this repo, unpushed). **Stack:** Python 3.12, stdlib only.

## What this is — and is not

Alethia here is a **heuristic policy layer** on the Core gateway pipeline.
Content goes in; a trust vector and a linguistic entropy measurement come
out; a policy decision is made from them; the decision and its evidence
are recorded in the SX-01 event/evidence stores, correlated by
request/task id. It is **not** a detector, not a semantic judge, and not
the separate Alethia prototype scorer (which is a detection scorer and
was deliberately not copied in). Every signal is a shape statistic over
the request's own text plus the existing heuristic screen's reason
codes. False positives and false negatives are expected by design.

## Pipeline wiring

```
TaskAPI.submit -> GatewayService.infer
  -> validate headers
  -> heuristic screen (flags only, reason codes)
  -> Alethia assess: entropy + trust vector + policy decision   [NEW]
       -> decision == block: GatewayError("alethia_blocked") BEFORE
          routing, so nothing is routed, executed, or sent to any backend
       -> decision == flag_for_review: gateway still runs; TaskAPI holds
          the result as awaiting_review for human release/reject
       -> decision == allow: gateway runs normally
  -> policy check -> route -> schedule -> adapter call -> validate
  -> telemetry: policy_decision event (every request) + screened event
     (flagged only) + routed/completed/failed events
  -> TaskAPI: task record (redacted unless persist_content) + flagged
     event for held tasks, all in the shared data dir
```

## Versioned schemas

### Input — `alethia/assessment-input/1.0`

The validated request's text fields, collected with exactly the same
shape as the heuristic screen: message contents plus payload `input` /
`texts` / `query` / `documents` strings. Texts live only in memory
during assessment and are never stored.

### Entropy measurement — `alethia/entropy/1.0`

| Field | Meaning |
|---|---|
| `bits_per_char` | Shannon entropy over characters, bits |
| `bits_per_token` | Shannon entropy over whitespace tokens, bits |
| `unique_token_ratio` | unique tokens / total tokens |
| `mean_token_length`, `max_token_length` | token length stats |
| `wordlike_fraction` | share of tokens shaped like ordinary words (1–20 letters after stripping sentence punctuation; long encoded blobs score 0) |
| `band` | `empty` / `short` (< 40 chars, too little signal) / `low` (bits/char < 2.5, degenerate/repetitive) / `high` (bits/char > 5.5, random/encoded-looking) / `normal` |
| `measured` | false for `empty`/`short` — no entropy penalty applied |

Ordinary English prose sits around 4.0–4.7 bits per character. Band
edges are heuristic calibrations, not universal constants: code,
compressed data, and non-English prose can land outside the band.

### Trust vector — `alethia/trust-vector/1.0`

| Field | Meaning |
|---|---|
| `screen_score` | 1.0 clean; fixed deduction per screen reason (credential_exfiltration 0.6, override_instructions / reveal_system_prompt 0.4, others 0.2), floored at 0.0 |
| `entropy_score` | 1.0 for `normal`/`short`/`empty`; 0.5 for `low`/`high` |
| `coherence_score` | the wordlike fraction |
| `trust_score` | MINIMUM of the three components — trust is only as strong as its weakest signal |
| `screen_reasons` | the screen reason codes (never content) |

Scores are rounded to 4 decimals so the same input always yields the
identical vector.

### Policy decision — `alethia/policy-decision/1.0`, policy `alethia/policy/1.0`

| Decision | Rule |
|---|---|
| `block` | a screened reason is in `block_reasons` (default: only `credential_exfiltration`). Raised as `GatewayError("alethia_blocked")` before routing. |
| `flag_for_review` | any other screened reason, an anomalous entropy band, or coherence below 0.5. Gateway still runs; TaskAPI holds the result. |
| `allow` | no trigger fired. |

`reasons` are rule codes (`block_reason:<code>`, `screen_reason:<code>`,
`entropy_band:<band>`, `coherence_low`, `no_trigger`) — never content.
The block set is intentionally narrow: heuristic reasons also match
benign text that merely discusses attacks, so blocking on every reason
would block legitimate security discussion. Widening the set is a
one-line `AlethiaPolicy` change with that tradeoff, and is covered by
test.

## Evidence contract (SX-01 stores, same correlation)

- `telemetry.jsonl`: a `policy_decision` event on **every** gateway
  request (`request_id`, `task_id`, `agent_id`, `operation`, `decision`,
  `trust_score`, `entropy_band`, `reasons`), plus the existing
  `screened` / `routed` / `completed` / `failed` events.
- `events.jsonl`: a `flagged` event for held tasks carrying screen
  reasons plus `alethia_decision`, `alethia_trust_score`,
  `alethia_entropy_band`, `alethia_reasons`.
- `tasks.json`: the task record keeps the full `alethia` assessment in
  its redacted result metadata (it contains no content, so it survives
  redaction).
- Correlation key is `request_id` / `task_id` throughout. Content never
  appears in any store: assessments carry numbers, bands, and codes
  only, and the stores' sanitizers strip content-bearing keys
  defensively.

## Known open gap (not fixed by SX-02)

The telemetry `routed` event still records `deployment_id` as null,
because routing is recorded before scheduler deployment selection. The
SX-02 evidence contract correlates by task/request id, so it does not
need deployment attribution — but deployment-level routing attribution
remains unimplemented. Fixing that recording point is small and still
open.

## Honest limits

- Entropy bands are shape statistics, not meaning: a repeated short
  phrase can stay in the `normal` band, and legitimate encoded/code
  content can land in `high`.
- The screen's reasons are keyword heuristics with false positives and
  false negatives; the policy layer inherits them.
- A `block` stops the pipeline, but a `flag_for_review` still runs the
  model call — the hold happens at the TaskAPI result, not at the
  backend. A reviewer must release or reject held tasks.
- Nothing here authenticates content, verifies provenance, or survives
  adversarial paraphrase. Those are SX-05 (adversarial validation)
  concerns, not claims made here.
