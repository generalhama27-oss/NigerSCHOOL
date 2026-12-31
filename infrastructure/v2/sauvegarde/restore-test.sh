#!/usr/bin/env bash
# Restaure la dernière sauvegarde dans une base jetable et la contrôle
set -euo pipefail
: "${RESTIC_REPOSITORY:?}" "${RESTIC_PASSWORD_FILE:?}"
tmp=$(mktemp -d); db=restore_test_$$
trap 'dropdb --if-exists "$db"; rm -rf "$tmp"' EXIT
restic restore latest --tag niger-school --target "$tmp" --quiet
createdb "$db"
pg_restore --exit-on-error -d "$db" "$(find "$tmp" -name db.dump)"
n=$(psql -d "$db" -Atc "select count(*) from pg_tables where schemaname='public'")
s=$(psql -d "$db" -Atc "select count(*) from students")
[ "$n" -gt 0 ] || { echo "ECHEC : base vide"; exit 1; }
echo "Restauration OK : $n tables, $s élèves"
