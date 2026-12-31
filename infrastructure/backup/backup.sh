#!/usr/bin/env bash
# Sauvegarde chiffrée : base + documents. Variables : PGDATABASE, DOCS_DIR, RESTIC_REPOSITORY, RESTIC_PASSWORD_FILE
set -euo pipefail
: "${PGDATABASE:?}" "${DOCS_DIR:?}" "${RESTIC_REPOSITORY:?}" "${RESTIC_PASSWORD_FILE:?}"
tmp=$(mktemp -d); trap 'rm -rf "$tmp"' EXIT
pg_dump -Fc -f "$tmp/db.dump"
pg_dumpall --roles-only -f "$tmp/roles.sql"
restic backup --quiet --tag niger-school "$tmp/db.dump" "$tmp/roles.sql" "$DOCS_DIR"
restic forget --quiet --tag niger-school --group-by host,tags --keep-daily 14 --keep-weekly 8 --keep-monthly 12 --prune
restic check --quiet
echo "Sauvegarde OK $(date -Is)"
