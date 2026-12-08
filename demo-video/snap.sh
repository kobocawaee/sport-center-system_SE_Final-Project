#!/usr/bin/env bash
# snap.sh save NAME  /  snap.sh load NAME   （sports_video 的快照）
set -e
cd "$(dirname "$0")/../sports-center"
docker compose stop api >/dev/null
if [ "$1" = save ]; then
  docker compose exec -T db psql -U sports -d postgres -c "DROP DATABASE IF EXISTS snap_$2;" -c "CREATE DATABASE snap_$2 TEMPLATE sports_video;"
else
  docker compose exec -T db psql -U sports -d postgres -c "DROP DATABASE IF EXISTS sports_video;" -c "CREATE DATABASE sports_video TEMPLATE snap_$2;"
fi
docker compose start api >/dev/null
for i in $(seq 1 60); do curl -s localhost:8000/api/v1/health | grep -q '"db":"ok"' && break; sleep 2; done
echo done
