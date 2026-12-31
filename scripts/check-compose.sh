#!/usr/bin/env bash
# Tests sur un projet Compose jetable, sans lire le .env de développement.
set -euo pipefail
cd "$(dirname "$0")/.."
tmp=$(mktemp -d)
project="nscheck-${tmp##*.}"
project=${project,,}
dc=(docker compose -p "$project" --env-file /dev/null -f docker-compose.yml)
cleanup() {
  "${dc[@]}" down -v --remove-orphans >/dev/null
  rm -rf "$tmp"
}
export NS_DB_NAME=ns_demo_check NS_CERT_DIR="$tmp/certs" NS_WEB_DIR="$tmp/web"
export NS_LAN_BIND=127.0.0.1:0 NS_TUNNEL_BIND=127.0.0.1:0
export NS_OWNER_PASSWORD=$(openssl rand -hex 24) NS_API_PASSWORD=$(openssl rand -hex 24)
export NS_JWT_SECRET=$(openssl rand -hex 48)
export NS_MFA_KEY=$(openssl rand -base64 32 | tr '+/' '-_')
trap cleanup EXIT
mkdir "$tmp/web" "$tmp/certs"
echo NigerSCHOOL > "$tmp/web/index.html"
openssl req -x509 -newkey rsa:2048 -nodes -days 1 -subj /CN=localhost \
  -addext subjectAltName=IP:127.0.0.1 -keyout "$tmp/certs/privkey.pem" -out "$tmp/certs/fullchain.pem" 2>/dev/null
"${dc[@]}" config -q
args=()
if [[ -n ${NS_BUILD_CA:-} ]]; then
  args+=(--secret "id=pip_ca,src=$NS_BUILD_CA")
fi
docker build "${args[@]}" -t "$project-api" -t "$project-migrate" backend
"${dc[@]}" up --no-build -d
"${dc[@]}" exec -T nginx nginx -t
lan=https://$("${dc[@]}" port nginx 443)
wan=https://$("${dc[@]}" port nginx 8443)
curlargs=(-fsS --cacert "$tmp/certs/fullchain.pem" --retry 8 --retry-all-errors --retry-delay 2)
curl "${curlargs[@]}" "$lan/api/v1/health" | grep -q '"ok"'
curl "${curlargs[@]}" --haproxy-protocol "$wan/api/v1/health" | grep -q '"ok"'
"${dc[@]}" run --rm --no-deps -T migrate python -m app.demo
"${dc[@]}" run --rm --no-deps -T migrate python -m app.demo_accounts > "$tmp/accounts"
for school in demo-a demo-b; do
  awk -v user="$school.direction" '$1==user {printf "{\"username\":\"%s\",\"password\":\"%s\"}",$1,$2}' "$tmp/accounts" > "$tmp/login"
  post=(-sS --cacert "$tmp/certs/fullchain.pem" -H 'Content-Type: application/json' --data-binary "@$tmp/login")
  curl "${post[@]}" -f -H 'X-Access: remote' "$lan/api/v1/auth/login" | grep -q access_token
  curl "${post[@]}" --haproxy-protocol -H 'X-Access: local' "$wan/api/v1/auth/login" | grep -q mfa_enrollment_required
done
echo "HTTPS local et distant, migrations et accès des deux directions validés"
