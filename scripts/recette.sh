#!/usr/bin/env bash
# Exercice fermé. Aucune connexion à une installation existante.
set -euo pipefail
umask 077
cd "$(dirname "$0")/../backend"
work=$(mktemp -d)
containers=()
cleanup() {
  for id in "${containers[@]}"; do docker stop "$id" >/dev/null || true; done
  rm -rf "$work"
}
trap cleanup EXIT
export POSTGRES_PASSWORD=$(openssl rand -hex 24)
start_db() {
  local id
  id=$(docker run --rm -d -e POSTGRES_PASSWORD -e POSTGRES_USER="$1" -p 127.0.0.1::5432 postgres:16-alpine)
  containers+=("$id")
  for attempt in {1..60}; do
    if docker exec "$id" pg_isready -h 127.0.0.1 -U "$1" -d postgres >/dev/null; then return; fi
    sleep 1
  done
  return 1
}
start_db postgres
export NS_DRILL_SOURCE=${containers[0]} NS_DRILL_DIR="$work"
port=$(docker port "$NS_DRILL_SOURCE" 5432/tcp | cut -d: -f2)
export NS_TEST_ADMIN_DSN="postgresql+psycopg://postgres:$POSTGRES_PASSWORD@127.0.0.1:$port/postgres?client_encoding=utf8"
python -B -m pytest -p no:cacheprovider -q
bash ../scripts/replay-drill.sh
