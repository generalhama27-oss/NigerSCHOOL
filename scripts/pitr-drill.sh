#!/usr/bin/env bash
# Uniquement sur le cluster jetable restauré par replay-drill.sh.
set -euo pipefail
target=$1
db=(docker exec -u postgres "$target")
"${db[@]}" sh -c 'mkdir -p /archive/base /archive/wal'
docker exec -i -u postgres "$target" sh < ../infrastructure/ops/base.sh
docker exec -i -u postgres "$target" sh -se <<'SH'
sql() { psql -U postgres -XqAt -v ON_ERROR_STOP=1 -d restored "$@"; }
sql -c "CREATE TABLE drill_marker AS SELECT code FROM establishments WHERE code IN ('DEMO-A','DEMO-B')"
sql -c "SELECT pg_create_restore_point('before_loss')"
sql -c 'DELETE FROM drill_marker'
test "$(sql -c 'SELECT count(*) FROM drill_marker')" = 0
file=$(sql -c 'SELECT pg_walfile_name(pg_switch_wal())')
for i in $(seq 1 60); do
  test -s "/archive/wal/$file" && break
  sleep 1
done
test -s "/archive/wal/$file"
cp -a /archive/base/2* /tmp/rescue
cd /tmp/rescue
cat >> postgresql.auto.conf <<'SETTINGS'
restore_command = 'cp /archive/wal/%f %p'
recovery_target_name = 'before_loss'
recovery_target_action = 'promote'
archive_mode = off
listen_addresses = ''
SETTINGS
touch recovery.signal
pg_ctl -D . -o '-p 5545 -k /tmp' -l /tmp/rescue.log -w start || { tail -20 /tmp/rescue.log; exit 1; }
trap 'pg_ctl -D . -m fast -w stop' EXIT
for i in $(seq 1 30); do
  test "$(sql -p 5545 -h /tmp -c 'SELECT pg_is_in_recovery()')" = f && break
  sleep 1
done
test "$(sql -p 5545 -h /tmp -c "SELECT string_agg(code,',' ORDER BY code) FROM drill_marker WHERE NOT pg_is_in_recovery()")" = DEMO-A,DEMO-B
echo "PITR validé avant suppression des deux marqueurs"
SH
