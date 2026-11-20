#!/bin/sh
# Roll back a deployed tree copy to a previous known-good backup copy.
#
# Usage: deploy/rollback.sh <backup_dir> <target_dir>
#
# - <backup_dir>: a previous known-good copy of the tree (a dated backup
#   directory, or a checkout of the last pushed commit). Must contain
#   apps/dashboard/server.py and pyproject.toml, and must pass the
#   import gate (tools/import_scan.py).
# - <target_dir>: the deployed tree copy to restore.
#
# What it does, in order:
#   1. Refuses unless the backup looks like a valid tree and passes the
#      import gate (stdlib-only, no third-party imports).
#   2. Saves the current target aside as <target>.pre-rollback-<stamp>
#      (including its data/ subdirectory, if any, so nothing is lost).
#   3. Replaces the target's code with the backup copy, preserving the
#      target's data/ directory: store files are append-only history
#      and are NEVER rolled back or deleted by this script.
#   4. Verifies the restored tree: import gate passes, and the
#      dashboard server module imports cleanly.
#
# What it does NOT do: start or stop any service, touch any container
# or volume, or modify store files. Restart the service and check
# /health and /ready afterwards (see deploy/rollback.md). Exits nonzero
# on any failure, before or after the copy.
set -eu

if [ "$#" -ne 2 ]; then
    echo "usage: rollback.sh <backup_dir> <target_dir>" >&2
    exit 2
fi

BACKUP=$1
TARGET=$2

if [ ! -f "$BACKUP/apps/dashboard/server.py" ] || [ ! -f "$BACKUP/pyproject.toml" ]; then
    echo "rollback: backup dir does not look like an ai-ecosystem tree: $BACKUP" >&2
    exit 1
fi

echo "rollback: verifying backup with the import gate..."
python3 "$BACKUP/tools/import_scan.py" "$BACKUP" > /dev/null

STAMP=$(date +%Y%m%d%H%M%S)
SAVED="$TARGET.pre-rollback-$STAMP"
if [ -e "$TARGET" ]; then
    echo "rollback: saving current target aside as $SAVED"
    mv "$TARGET" "$SAVED"
fi

echo "rollback: restoring backup copy..."
mkdir -p "$TARGET"
cp -a "$BACKUP/." "$TARGET/"

# Preserve the pre-rollback data directory: store files are history and
# are never rolled back. (A production deploy keeps stores in a volume
# outside the tree, so this is normally a no-op.)
if [ -d "$SAVED/data" ]; then
    echo "rollback: preserving pre-rollback data/ directory"
    rm -rf "$TARGET/data"
    cp -a "$SAVED/data" "$TARGET/data"
fi

echo "rollback: verifying restored tree..."
python3 "$TARGET/tools/import_scan.py" "$TARGET" > /dev/null
cd "$TARGET" && python3 -c "import apps.dashboard.server, core.health; print('import smoke ok')"

echo "rollback: done. Restart the service, then check /health and /ready."
echo "rollback: previous target saved at $SAVED (delete it once verified)."
