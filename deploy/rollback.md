# Rollback procedure (SX-07)

## When to roll back

Roll back when a new deploy fails any of these, after it is serving:

- `GET /health` does not answer 200.
- `GET /ready` answers 503 (a store file is corrupt or unreadable).
- The import gate fails (`python3 tools/import_scan.py .`).
- The test suite fails, or the dashboard index does not render.

Do not roll back to fix store corruption: rollback restores **code**,
never data. A corrupt store file is repaired by restoring that file
from backup, not by restoring old code.

## What "previous known-good version" means here

The local tree is not a git repo (it is published with the
snapshot-push workflow), so a version is identified one of two ways:

1. The last pushed GitHub commit of the repo (preferred identity), or
2. A dated backup copy of the tree taken before the deploy
   (for example `backups/ai-ecosystem-2026-10-27/`).

Before any deploy, take a backup copy and record which commit it
matches. A rollback without a known-good backup is not a procedure,
it is a guess.

## Procedure

1. Stop the service (or stop routing traffic to it).
2. Run the rollback script from the repo root:
   `sh deploy/rollback.sh <backup_dir> <target_dir>`
   The script verifies the backup with the import gate, saves the
   current target aside as `<target>.pre-rollback-<timestamp>`
   (including its `data/` directory), restores the backup copy,
   preserves the pre-rollback `data/` directory, and re-verifies the
   restored tree (import gate + module import smoke).
3. Restart the service.
4. Verify, in order:
   - `GET /health` answers 200.
   - `GET /ready` answers 200 (all four stores parse).
   - `GET /` renders the dashboard index.
   - `GET /metrics` answers 200.
   - The test suite passes: `python3 -m unittest discover -s tests -t .`
5. Only after all five checks pass, delete the
   `<target>.pre-rollback-<timestamp>` copy.

## Data handling (read this before rolling back)

Store files (`tasks.json`, `workflows.json`, `events.jsonl`,
`telemetry.jsonl`) are append-only history. In production they live in
a volume outside the image (`/data`, see `compose.app.yaml`), so
replacing the image never touches them. This script additionally
preserves a `data/` directory inside the target tree. Rolling back
code does not delete, rewrite, or rewind store files.

## Dry-run record (2026-10-27, non-production directory)

The procedure above was dry-run in a temporary directory (see
`sx07-proof-run/`): a "current" copy was deliberately broken, the
script restored the known-good backup copy, the pre-rollback `data/`
directory survived intact, and all five verification checks passed
afterwards (import gate, `/health`, `/ready`, index, `/metrics`).
No production system exists yet, so a production rollback is still
unproven — the procedure and its verification steps are what is
proven here, not a live incident recovery.

## Honest boundary

No container image has been built or run in this environment (the
container runtime cannot start here), so `docker build`, `docker run`,
and `docker compose up` steps are validated statically only
(Dockerfile/compose contents, `.dockerignore` hygiene, healthcheck
definitions). A real container deploy and a real rollback of one are
still pending real infrastructure.
