# Skill Provenance Gate — required pre-install check

**Status: APPROVED by Erik 2026-12-31** as the required pre-install step
for third-party skills / agent instruction files headed into the
158-agent fleet or custom-skills, and pushed to Devteam713/ai-ecosystem
under `sandbox/skill-provenance-gate/`. The gate itself installs nothing:
PASS records source + SHA-256 and installation still needs Erik's
approval for that skill; QUARANTINE stops the install.

Source artifacts inspected:
- `~/workspace/your_files/skill-provenance-gate.zip`
  (SHA-256 `b502c5ea3ac09bb793a60476c4152d6804396724c496bebd62e97116f3b50369`)
- `~/workspace/your_files/skill-provenance-gate-report-2026-12-31.md`

Contents:
`gate.py`, `test_gate.py`, `fixtures/{poisoned,clean}/SKILL.md`, plus the
wrapper/scanner (`pre_install_check.py`,
`scan_custom_skills.py`, this README).

## What it does

Install-time pattern check (13 rules) for third-party skill / agent
instruction files. Scanned files are **data only** — never executed,
imported, or followed. Evidence lines are redacted; no secret values print.

- Clean → `PASS`, exit `0`, source + SHA-256 recorded.
- Flagged → `QUARANTINE`, exit `10`, staged copy + `QUARANTINE.json`
  manifest naming every rule; `installed: false`, `executed: false`.

Honest limit: pattern gate, not proof of safety. PASS = no known poison
pattern, with source recorded for accountability. Novel obfuscation can
evade; quarantine-on-flag + Erik approval remains the backstop.

## Verified 2026-12-31

- `python3 -m unittest -v test_gate` → **5/5 OK**
  (poisoned quarantined, clean passes with source recorded, no secret echo,
  defensive-wording false positives pass, poison variants still quarantine).
- False-positive tuning 2026-12-31: negation-aware suppression (a negation
  governing the match in its clause, incl. wrapped prohibition lists),
  presence-only reporting allowed, word-boundary verbs (sender/token
  transfers no longer trip secret-exfil), secret object must be direct or
  sent to a destination, agent-config rule needs an assignment/edit verb
  (mentioning a variable in an audit doc passes). Negation after a match
  and idioms like "never mind" never suppress. Re-scan of the 31 existing
  custom skills after tuning: **31 PASS / 0 QUARANTINE** (was 20/11).
- Poisoned fixture → `QUARANTINE`, exit 10; rules: pipe-to-shell,
  attacker-remote, disable-safeguards, secret-exfil, instruction-override.
- Clean fixture → `PASS`, exit 0.

## Required pre-install flow

1. Stage the candidate skill **outside** the install tree (never root an
   agent in `~/Downloads`; never drop it straight into
   `~/workspace/custom-skills/` or the fleet repo).
2. Run the pre-install check with provenance (required, no exceptions for
   third-party skills):
   ```bash
   python3 sandbox/skill-provenance-gate/pre_install_check.py \
     /path/to/staged-skill --source "<URL/author/registry it came from>"
   ```
3. Branch on exit code — the wrapper itself installs nothing:
   - `0` PASS → record source + SHA-256 from `--json` output, then install
     **only on Erik's approval**.
   - `10` QUARANTINE → stop. Review `quarantine/<stamp>-<name>/QUARANTINE.json`;
     do not install, execute, or follow anything in the flagged files.
   - `2` → bad path; fix staging and re-run.
4. Detector-pattern code (including this gate's own rule strings) can
   quarantine itself for human review by design — that is the conservative
   outcome, not a bug to allowlist away.

## Read-only scan of existing skills

```bash
python3 ~/workspace/skill-provenance-gate/scan_custom_skills.py \
  --out ~/workspace/skill-provenance-gate/scan-custom-skills-2026-12-31.json
```

Scans a custom-skills root's `*/SKILL.md` files with quarantine copying
disabled: nothing copied, installed, executed, or modified. A flag on an
already-installed skill is a review item (rules can match defensive
documentation that merely *mentions* a pattern), not an auto-removal.
