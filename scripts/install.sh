#!/usr/bin/env bash
# Installation neuve. Ne jamais régénérer les secrets d'une installation existante.
set -euo pipefail
cd "$(dirname "$0")/.."
init() {
  umask 077
  local file=$1
  [[ ! -e $file && ! -L $file ]] || { echo "Configuration existante conservée" >&2; exit 1; }
  (set -C; cat > "$file" <<ENV
COMPOSE_FILE=docker-compose.yml:infrastructure/ops/wal.yml
NS_ARCHIVE_DIR=/mnt/nigerschool-backup/postgres
NS_LAN_BIND=127.0.0.1:443
NS_TUNNEL_BIND=127.0.0.1:8443
NS_DB_NAME=niger_school
NS_OWNER_PASSWORD=$(openssl rand -hex 32)
NS_API_PASSWORD=$(openssl rand -hex 32)
NS_JWT_SECRET=$(openssl rand -hex 48)
NS_MFA_KEY=$(openssl rand -base64 32 | tr '+/' '-_')
ENV
  )
}
launch() {
  local -a dc=(docker compose "$@")
  "${dc[@]}" config -q
  "${dc[@]}" run --rm --no-deps -T --entrypoint sh db -ec '
    mkdir -p /archive/base /archive/wal
    chown postgres:postgres /archive /archive/base /archive/wal
    chmod 700 /archive /archive/base /archive/wal'
  "${dc[@]}" up --no-build -d --wait --wait-timeout 180
  "${dc[@]}" exec -T nginx nginx -t
  "${dc[@]}" exec -T -u postgres db sh < infrastructure/ops/base.sh
  "${dc[@]}" exec -T db sh -ec '
    psql -U "$POSTGRES_USER" -d "$POSTGRES_DB" -v ON_ERROR_STOP=1 -c "SELECT pg_switch_wal()"
    for i in $(seq 1 30); do
      test "$(psql -U "$POSTGRES_USER" -d "$POSTGRES_DB" -Atc "SELECT archived_count>0 FROM pg_stat_archiver")" = t && exit 0
      sleep 1
    done
    exit 1'
}
case ${1:-} in
  init) init .env ;;
  check|install)
    for tool in node npm docker restic python3 openssl flock; do command -v "$tool" >/dev/null; done
    test -s .env
    docker compose config -q
    docker compose config --format json | python3 -c 'import json,sys
db=json.load(sys.stdin)["services"]["db"]
if "archive_mode=on" not in db.get("command",[]) or not any(v["target"]=="/archive" and v["source"]=="/mnt/nigerschool-backup/postgres" for v in db["volumes"]): sys.exit("Configuration WAL requise")'
    mountpoint -q /mnt/nigerschool-backup
    test -s infrastructure/nginx/certs/privkey.pem
    openssl x509 -checkend 86400 -noout -in infrastructure/nginx/certs/fullchain.pem
    [[ $1 == install ]] || exit 0
    if [[ -n $(docker compose ps -aq db) || -n $(ls -A /mnt/nigerschool-backup/postgres 2>/dev/null) ]]; then
      echo "Installation existante, utiliser la procédure de mise à jour" >&2; exit 1
    fi
    mkdir -m 700 -p /mnt/nigerschool-backup/postgres
    (cd web; npm ci; npm run build; chmod -R a+rX dist)
    docker compose build
    launch ;;
  services)
    [[ $PWD == /opt/NigerSCHOOL && $EUID == 0 ]]
    test -s /etc/nigerschool/monitor.env
    test -s /etc/nigerschool/backup.env
    install -m 644 infrastructure/{backup,ops}/nigerschool-*.{service,timer} /etc/systemd/system/
    systemctl daemon-reload
    systemctl start nigerschool-backup.service
    systemctl enable --now nigerschool-{backup,base,monitor}.timer ;;
  drill)
    [[ ${2:-} == nscheck-* && -d ${3:-}/archive ]]
    init "$3/test.env"
    NS_ARCHIVE_DIR="$3/archive" launch -p "$2" --env-file "$3/test.env" -f docker-compose.yml -f infrastructure/ops/wal.yml -f "$3/lan.yml" ;;
  *) echo "Usage: bash scripts/install.sh init|check|install|services"; exit 2 ;;
esac
