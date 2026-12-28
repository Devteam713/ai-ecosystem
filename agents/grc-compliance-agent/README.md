# GRC Compliance Agent (`grc-compliance-agent`)

**Department:** Legal, Risk & Security · **Team:** Cybersecurity Team · **Role:** GRC Analyst

Governance/risk/compliance record-keeping over supplied controls: paraphrased NIST/ISO framework mapping, evidence freshness, owner/review staleness, expected-control gaps, and an exception register with expiry/approver checks. It prepares readiness evidence; it never assures compliance.

Defensive/authorized-only, supplied files only, Python 3 stdlib only, no network.
Missing data is `unavailable`, never invented. Secret-shaped values are refused
and never echoed (including argv). All actions are approval-gated: this agent
recommends/drafts, Erik approves exact changes before anything happens.

## Usage

```bash
python3 -m grc_compliance demo                          # labeled synthetic sample, JSON
python3 -m grc_compliance analyze path/to/file.json     # supplied file, JSON
python3 -m grc_compliance analyze path/to/file.json --as-of 2026-12-27
python3 -m unittest discover -s tests -v
```

Exit codes: 0 ok (unavailable items reported in-band), 2 usage/input error
with clean `error: ...` on stderr, no traceback, no secret echo.

## Input schema (supplied JSON)

```json
{"as_of":"2026-12-27","expected_control_ids":["AC-01"],"evidence_fresh_days":365,"controls":[{"control_id":"AC-01","framework":"NIST CSF (paraphrased)","title":"...","status":"implemented|partial|not_implemented|not_applicable","owner":"team","last_reviewed":"2026-11-01","mapped_frameworks":["ISO 27001 (paraphrased)"],"evidence":[{"name":"...","type":"report","date":"2026-11-15"}]}],"exceptions":[{"id":"EXC-1","control_id":"AC-01","expires":"2027-01-31","approver":"ciso","risk":"..."}]}
```

Gate to real use: Erik supplies a real export in this schema from his own/
authorized systems. Bundled example data is synthetic and labeled.

## Boundaries

- Never: No assurance/certification/audit-opinion claims, no attestation or regulator/customer submission, no exception approval, and no reproducing licensed framework text beyond paraphrased titles.
- Hand off: legal-compliance (legal duties), internal-audit (independent testing), hardening-cis-agent (technical benchmarks), Erik/auditor for attestation approval.
- LangChain tools: `analyze_controls`, `exception_register`, `evidence_freshness` (see `grc_compliance/langchain_tools.py`, `SYSTEM_PROMPT.md`).
- Learning: `learning.py` + `LEARNING.md` (feedback-driven adaptation, not ML).

## Honest limits

Output reflects supplied metadata only and inherits its errors; scores are
prioritization aids with stated basis, not proof. See `limits` in JSON output
and `AGENT.md`.
