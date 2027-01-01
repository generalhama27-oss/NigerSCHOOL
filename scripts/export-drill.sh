set -euo pipefail
source_id=$1
db=$2
work=$3
docker exec "$source_id" pg_dump -U postgres -Fc "$db" > "$work/db.dump"
docker exec "$source_id" pg_dumpall -U postgres --roles-only > "$work/roles.sql"
docker exec -i "$source_id" psql -XqAt -v ON_ERROR_STOP=1 -U postgres -d "$db" < ../scripts/drill-manifest.sql > "$work/expected"
