#!/usr/bin/env bash
set -euo pipefail
umask 077
work=${NS_DRILL_DIR:?}
export RESTIC_CACHE_DIR="$work/cache"
export RESTIC_REPOSITORY="$work/repository" RESTIC_PASSWORD_FILE="$work/key"
restic check -q --read-data
start=$SECONDS
target=$(docker run --rm -d -e POSTGRES_PASSWORD -e POSTGRES_USER=postgres -p 127.0.0.1::5432 postgres:16-alpine sh -ec '
  mkdir -p /archive/wal /archive/base
  chown -R postgres /archive
  exec docker-entrypoint.sh postgres -c archive_mode=on -c archive_library=basic_archive -c basic_archive.archive_directory=/archive/wal -c archive_timeout=300')
trap 'docker stop "$target" >/dev/null' EXIT
restic restore latest --tag niger-school --target "$work/recovered" -q
tar -xOf "$work/recovered/documents.tar" ./temoin.txt | cmp - "$work/docs/temoin.txt"
for i in {1..60}; do
  if docker exec "$target" pg_isready -h 127.0.0.1 -U postgres -d postgres >/dev/null; then break; fi
  sleep 1
done
sed '/^CREATE ROLE postgres;$/d' "$work/recovered/roles.sql" | docker exec -i "$target" psql -Xq -v ON_ERROR_STOP=1 -U postgres -d postgres
docker exec "$target" createdb -U postgres -O postgres restored
docker exec -i "$target" pg_restore --exit-on-error -U postgres -d restored < "$work/recovered/db.dump"
docker exec -i "$target" psql -XqAt -v ON_ERROR_STOP=1 -U postgres -d restored < ../scripts/drill-manifest.sql > "$work/actual"
diff -u "$work/expected" "$work/actual"
echo "Restauration et comparaison de $(wc -l < "$work/actual") tables en $((SECONDS-start)) s"
grep -E '^(students|disciplinary_records|payments|report_cards|enrollments|mobile_actions)\|' "$work/actual" | cut -d'|' -f1,2
port=$(docker port "$target" 5432/tcp | cut -d: -f2)
export NS_DATABASE_URL="postgresql+psycopg://ns_api:test-api-password@127.0.0.1:$port/restored?client_encoding=utf8"
export NS_JWT_SECRET=$(openssl rand -hex 48)
export NS_MFA_KEY=$(openssl rand -base64 32 | tr '+/' '-_')
docker exec "$target" psql -XqAt -U postgres -d restored -c "SELECT username,id,establishment_id FROM users WHERE username IN ('demo-a.parent','demo-b.parent','demo-a.direction','demo-b.direction')" > "$work/actors"
PYTHONPATH=".:${PYTHONPATH:-}" python ../scripts/drill-load.py "$work/actors"
bash ../scripts/pitr-drill.sh "$target"
