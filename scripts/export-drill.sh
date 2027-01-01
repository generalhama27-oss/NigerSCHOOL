set -euo pipefail
source_id=$1
db=$2
work=$3
export RESTIC_CACHE_DIR="$work/cache" RESTIC_REPOSITORY="$work/repository" RESTIC_PASSWORD_FILE="$work/key"
openssl rand -hex 32 > "$RESTIC_PASSWORD_FILE"
restic init -q
export DOCS_DIR="$work/docs"
mkdir "$DOCS_DIR"
echo "DEMO-A DEMO-B" > "$DOCS_DIR/temoin.txt"
NS_BACKUP_LOCK="$work/lock" NS_BACKUP_MODE=drill PGUSER=postgres PGDATABASE="$db" \
  bash ../infrastructure/backup/backup.sh
docker exec -i "$source_id" psql -XqAt -v ON_ERROR_STOP=1 -U postgres -d "$db" < ../scripts/drill-manifest.sql > "$work/expected"
