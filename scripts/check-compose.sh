#!/usr/bin/env bash
# Tests sur un projet Compose jetable, sans lire le .env de développement.
set -euo pipefail
umask 077
cd "$(dirname "$0")/.."
tmp=$(mktemp -d)
project="nscheck-${tmp##*.}"
project=${project,,}
# Seul le proxy dispose d'une interface vers l'hôte.
cat > "$tmp/lan.yml" <<'YAML'
services:
  nginx:
    networks: [front]
networks:
  internal:
    internal: true
  front: {}
YAML
export NS_ARCHIVE_DIR="$tmp/archive"
mkdir "$NS_ARCHIVE_DIR"
dc=(docker compose -p "$project" --env-file /dev/null -f docker-compose.yml -f infrastructure/ops/wal.yml -f "$tmp/lan.yml")
cleanup() {
  "${dc[@]}" down -v --remove-orphans >/dev/null
  docker run --rm -v "$tmp/archive:/archive" postgres:16 chown -R "$(id -u):$(id -g)" /archive
  rm -rf "$tmp"
}
export NS_DB_NAME=ns_demo_check NS_CERT_DIR="$tmp/certs" NS_WEB_DIR="$tmp/web"
export NS_LAN_BIND=127.0.0.1:0 NS_TUNNEL_BIND=127.0.0.1:0
export NS_OWNER_PASSWORD=$(openssl rand -hex 24) NS_API_PASSWORD=$(openssl rand -hex 24)
export NS_JWT_SECRET=$(openssl rand -hex 48)
export NS_MFA_KEY=$(openssl rand -base64 32 | tr '+/' '-_')
trap cleanup EXIT
mkdir "$tmp/web" "$tmp/certs"
if [[ ${NS_REHEARSE:-0} == 1 ]]; then
  cp -R web/dist/. "$tmp/web/"
  chmod -R a+rX "$tmp/web"
else
  echo NigerSCHOOL > "$tmp/web/index.html"
fi
openssl req -x509 -newkey rsa:2048 -nodes -days 1 -subj /CN=localhost \
  -addext subjectAltName=IP:127.0.0.1 -keyout "$tmp/certs/privkey.pem" -out "$tmp/certs/fullchain.pem" 2>/dev/null
"${dc[@]}" config -q
args=()
if [[ -n ${NS_BUILD_CA:-} ]]; then
  args+=(--secret "id=pip_ca,src=$NS_BUILD_CA")
fi
docker build "${args[@]}" -t "$project-api" -t "$project-migrate" backend
bash scripts/install.sh drill "$project" "$tmp"
"${dc[@]}" exec -T nginx nginx -t
lan=https://$("${dc[@]}" port nginx 443)
wan=https://$("${dc[@]}" port nginx 8443)
curlargs=(-fsS --cacert "$tmp/certs/fullchain.pem" --retry 8 --retry-all-errors --retry-delay 2)
curl "${curlargs[@]}" "$lan/api/v1/health" | grep -q '"ok"'
curl "${curlargs[@]}" --haproxy-protocol "$wan/api/v1/health" | grep -q '"ok"'
"${dc[@]}" run --rm --no-deps -T migrate python -m app.demo
"${dc[@]}" run --rm --no-deps -T migrate python -m app.demo_accounts > "$tmp/accounts"
"${dc[@]}" exec -T api python -c 'assert not any(row.split()[1]=="00000000" for row in open("/proc/net/route").readlines()[1:])'
if [[ ${NS_REHEARSE:-0} == 1 ]]; then
  # Chromium also checks the worker script against the ephemeral TLS certificate.
  export NS_REHEARSAL_SPKI=$(openssl x509 -in "$tmp/certs/fullchain.pem" -pubkey -noout |
    openssl pkey -pubin -outform der | openssl dgst -sha256 -binary | openssl base64 -A)
  python scripts/rehearse.py "$lan" "$tmp/accounts"
fi
for school in demo-a demo-b; do
  awk -v user="$school.direction" '$1==user {printf "{\"username\":\"%s\",\"password\":\"%s\"}",$1,$2}' "$tmp/accounts" > "$tmp/login"
  post=(-sS --cacert "$tmp/certs/fullchain.pem" -H 'Content-Type: application/json' --data-binary "@$tmp/login")
  curl "${post[@]}" -f -H 'X-Access: remote' "$lan/api/v1/auth/login" > "$tmp/session"
  python -c 'import json,sys; print("Authorization: Bearer "+json.load(sys.stdin)["access_token"])' < "$tmp/session" > "$tmp/auth"
  curl "${curlargs[@]}" -H "@$tmp/auth" -X PUT "$lan/api/v1/portal/language/ha" > /dev/null
  curl "${curlargs[@]}" -H "@$tmp/auth" "$lan/api/v1/portal" | python -c 'import json,sys; assert json.load(sys.stdin)["language"]=="ha"'
  awk -v user="$school.parent" '$1==user {printf "{\"username\":\"%s\",\"password\":\"%s\"}",$1,$2}' "$tmp/accounts" > "$tmp/parent"
  curl "${curlargs[@]}" -H 'Content-Type: application/json' --data-binary "@$tmp/parent" "$lan/api/v1/auth/login" |
    python -c 'import json,sys; print("Authorization: Bearer "+json.load(sys.stdin)["access_token"])' > "$tmp/auth"
  curl "${curlargs[@]}" -H "@$tmp/auth" "$lan/api/v1/family/snapshot" | python -c 'import json,sys; assert json.load(sys.stdin)["children"]'
  curl "${post[@]}" --haproxy-protocol -H 'X-Access: local' "$wan/api/v1/auth/login" | grep -q mfa_enrollment_required
done
echo "HTTPS local et distant, migrations et accès des deux directions validés"
export NS_HEALTH_URL="$lan/api/v1/health" NS_CA_FILE="$tmp/certs/fullchain.pem"
export NS_REMOTE_ONLY=1 NS_STATE="$tmp/state" NS_ALERT_URL=""
python -c 'import sys; from infrastructure.ops.monitor import sql; assert sql(sys.argv[1:])' "${dc[@]}"
monitor() { python infrastructure/ops/monitor.py; }
monitor
"${dc[@]}" stop api
if monitor > "$tmp/alert"; then exit 1; fi
grep -q incident "$tmp/alert"
if monitor > "$tmp/repeat"; then exit 1; fi
test ! -s "$tmp/repeat"
"${dc[@]}" start api
curl "${curlargs[@]}" "$NS_HEALTH_URL" >/dev/null
monitor | grep -q recovered
echo "Panne, déduplication et rétablissement validés"
