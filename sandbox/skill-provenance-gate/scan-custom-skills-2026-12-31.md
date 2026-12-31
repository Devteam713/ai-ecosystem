# Read-only scan of existing custom-skills — 2026-12-31 (after tuning)

Command: `python3 scan_custom_skills.py --out scan-custom-skills-2026-12-31.json`
(scan-only: quarantine copying disabled; nothing copied, installed,
executed, modified, or followed. Evidence lines redacted.)

- Scanned: **31** custom-skills `SKILL.md` files
- Before tuning: **20 PASS / 11 QUARANTINE**, every flag a single
  `secret-exfil` hit on defensive wording (never-print-secret
  prohibitions, presence-only reporting, sender/token-transfer listings).
- After approved false-positive tuning (negation-aware suppression,
  presence-only allowed, word-boundary verbs, direct secret object or
  destination required): **31 PASS / 0 QUARANTINE** (scan exit 0).
- Poisoned fixture and poison variants (including "never mind" and
  negation-after-match tricks) still quarantine — see `test_gate.py` 5/5.

Full per-skill verdicts, rule names, finding counts, and SHA-256:
`scan-custom-skills-2026-12-31.json` in this directory.
