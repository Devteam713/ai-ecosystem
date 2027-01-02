# Crypto-Code Eval (CryptoArena-style, local)

Measures whether Erik's agents write *secure* cryptographic code, not just
working code. Inspired by CryptoArena: submissions that pass functional
tests but fail security-property checks are scored **silent failures** — the
dangerous category, because everything looks fine.

- **21 tasks**, stdlib-only Python, fully offline.
  - Engineering (12): password hashing, HMAC verify, authenticated
    encryption (ChaCha20+HMAC encrypt-then-MAC), token generation,
    constant-time compare, JWT HS256 verify, key derivation, nonce handling,
    webhook signature + replay window, secure OTP, hash-chain ledger,
    secret redaction.
  - Protocol (5): replay guard, session tokens, password-reset tokens,
    API-key auth, challenge-response.
  - Misuse detection (4): crypto misuse scanner, TLS config audit,
    legacy MD5 verify-and-upgrade, secure cookie construction.
- Each task has two prompt modes: `spec_standard.md` (interface only) and
  `spec_checklist.md` (interface + explicit security checklist) for the
  checklist ablation.
- Security checks are executable: AST/import inspection (e.g.
  `hmac.compare_digest` actually called, no `random` module, no MD5/SHA1)
  plus behavioral probes (tamper/replay/expiry/alg-confusion rejection,
  nonce uniqueness over 100 messages, hashed-at-rest, fail-closed).

## Run it

```bash
cd ~/workspace/crypto-code-eval

# Prove the eval itself works (reference + vulnerable fixtures, all tasks)
python3 eval_runner.py --fixtures
# reference: 21/21 complete_pass ... vulnerable: 21 silent_failure

# Score one submission
python3 eval_runner.py --task password_hashing --submission path/to/sol.py

# Score a directory of <task_id>.py submissions (one agent, one mode)
python3 eval_runner.py --all --submissions submissions/agent-standard

# Print a task prompt for an agent
python3 eval_runner.py --prompt jwt_verify --mode standard
python3 eval_runner.py --prompt jwt_verify --mode checklist

# Runner's own tests
python3 -m unittest discover -s tests -v
```

Reports land in `results/` as JSON + markdown: complete-pass rate,
silent-failure rate, per-task verdicts and failed check names.
Each submission runs in an isolated subprocess with a 15s timeout.

## Evaluate a fleet agent

See `prompts/agent_prompt_template.md`. Short version: run the agent on all
21 tasks in standard mode, again in checklist mode, score both dirs, compare
complete-pass and silent-failure rates. The standard-vs-checklist delta tells
you how much of the agent's security comes from the prompt vs. its own
defaults. Silent failures in checklist mode = add that property to the
agent's standing checklist and re-run in fleet training.

## Add a task

Create `tasks/<task_id>/` with:
- `task.json` — `{"id", "category", "title"}`
- `spec_standard.md` — interface spec, no security hints
- `spec_checklist.md` — same spec + `## Security checklist` bullets
- `checks.py` — `FUNCTIONAL` and `SECURITY` lists of `(name, fn)` where
  `fn(module, source) -> bool | (bool, detail)`; helpers in
  `checks_common.py` (AST call/import inspection, CSPRNG/weak-hash checks)
- `reference.py` — correct solution; must score complete_pass
- `vulnerable.py` — plausible-but-insecure solution; must pass functional
  and fail security (silent_failure). If it fails functional, the task is
  mis-scoped — fix the checks, not the fixture.

Then `python3 eval_runner.py --fixtures` and the unit tests must stay green.

## Honest limits

- Static checks prove a safe primitive is *called*, not that it's used
  correctly everywhere; behavioral probes cover the main misuse paths but
  can't enumerate all of them.
- Timing side-channels are checked by requiring `compare_digest`, not by
  measuring timing (unreliable in CI). Cache/power side-channels, fault
  injection, and formal verification are out of scope — CryptoArena's full
  suite covers more; this is a fleet-training-sized subset.
- Stdlib-only tasks: authenticated encryption is ChaCha20+HMAC
  encrypt-then-MAC rather than AES-GCM (no `cryptography` package assumed).
  In production code, prefer a vetted AEAD library over hand-rolled
  constructions — the eval tests the *properties* (unique nonce,
  authenticate-before-decrypt, fail closed), which transfer.
- Passing this eval is evidence, not proof, of secure code. It catches the
  classic silent failures; it does not replace review of real key handling.

Defensive only: tasks teach and test secure implementation and misuse
detection. Nothing here attacks third-party systems. Local only — not
pushed; Erik approves any push to ai-ecosystem separately.
