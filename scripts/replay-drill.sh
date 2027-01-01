#!/usr/bin/env bash
set -euo pipefail
umask 077
work=${NS_DRILL_DIR:?}
export RESTIC_CACHE_DIR="$work/cache"
export RESTIC_REPOSITORY="$work/repository" RESTIC_PASSWORD_FILE="$work/key"
openssl rand -hex 32 > "$RESTIC_PASSWORD_FILE"
cd "$work"
restic init -q
restic backup -q --tag niger-school db.dump roles.sql
restic check -q --read-data
cd - >/dev/null
start=$SECONDS
target=$(docker run --rm -d -e POSTGRES_PASSWORD -e POSTGRES_USER=postgres -p 127.0.0.1::5432 postgres:16-alpine)
trap 'docker stop "$target" >/dev/null' EXIT
restic restore latest --tag niger-school --target "$work/recovered" -q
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
grep -E '^(students|payments|report_cards|enrollments|mobile_actions)\|' "$work/actual" | cut -d'|' -f1,2
port=$(docker port "$target" 5432/tcp | cut -d: -f2)
export NS_DATABASE_URL="postgresql+psycopg://ns_api:test-api-password@127.0.0.1:$port/restored?client_encoding=utf8"
export NS_JWT_SECRET=$(openssl rand -hex 48)
export NS_MFA_KEY=$(openssl rand -base64 32 | tr '+/' '-_')
docker exec "$target" psql -XqAt -U postgres -d restored -c "SELECT username,id,establishment_id FROM users WHERE username IN ('demo-a.parent','demo-b.parent','demo-a.direction','demo-b.direction')" > "$work/actors"
PYTHONPATH=".:${PYTHONPATH:-}" python ../scripts/drill-load.py "$work/actors"
