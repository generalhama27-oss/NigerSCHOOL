#!/usr/bin/env bash
# Une instance par dépôt Restic. Le dépôt doit être initialisé sur un support indépendant.
set -euo pipefail
umask 077
: "${PGDATABASE:?}" "${RESTIC_REPOSITORY:?}" "${RESTIC_PASSWORD_FILE:?}"
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
exec 9>"${NS_BACKUP_LOCK:-/run/nigerschool-backup.lock}"
flock -n 9 || { echo "Sauvegarde déjà en cours" >&2; exit 1; }
cmd=()
case "${NS_BACKUP_MODE:-postgres}" in
  postgres) ;;
  compose) cmd=(docker compose exec -T db) ;;
  drill) cmd=(docker exec "${NS_DRILL_SOURCE:?}") ;;
  *) exit 2 ;;
esac
user=()
if [[ -n ${PGUSER:-} ]]; then user=(-U "$PGUSER"); fi
"${cmd[@]}" pg_dump "${user[@]}" -Fc -d "$PGDATABASE" > "$tmp/db.dump"
"${cmd[@]}" pg_dumpall "${user[@]}" --roles-only > "$tmp/roles.sql"
test -s "$tmp/db.dump" && test -s "$tmp/roles.sql" || exit 1
if [[ -n ${DOCS_DIR:-} ]]; then
  tar -C "$DOCS_DIR" -cf "$tmp/documents.tar" .
fi
# Les chemins du dépôt et du fichier de clé doivent être absolus.
(cd "$tmp" && restic backup --quiet --tag niger-school .)
restic check --quiet
restic forget --quiet --tag niger-school --group-by host,tags --keep-daily 14 --keep-weekly 8 --keep-monthly 12 --prune
echo "Sauvegarde OK $(date -Is)"
