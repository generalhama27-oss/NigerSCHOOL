#!/bin/sh
# À lancer dans le conteneur PostgreSQL, sous son compte système postgres.
set -eu
umask 077
root=/archive/base
name=$(date -u +%Y%m%dT%H%M%SZ)
dir="$root/$name.partial"
mkdir "$dir"
pg_basebackup -U "${POSTGRES_USER:-postgres}" -D "$dir" -X stream --checkpoint=fast
pg_verifybackup "$dir"
mv "$dir" "$root/$name"
echo "Copie physique vérifiée $name"
