#!/usr/bin/env bash
# 重建錄影專用資料庫 sports_video（不碰 sports_dev / sports_test）
set -e
cd "$(dirname "$0")/../sports-center"
docker compose stop api >/dev/null
docker compose exec -T db psql -U sports -d postgres -c "DROP DATABASE IF EXISTS sports_video;" -c "CREATE DATABASE sports_video;"
docker compose start api >/dev/null
for i in $(seq 1 60); do curl -s localhost:8000/api/v1/health | grep -q '"db":"ok"' && break; sleep 2; done
docker compose exec -T api python -m app.cli create-admin --username admin --name 管理員 --password Admin1234
docker compose exec -T api python -m app.cli seed-demo
curl -s -X POST localhost:8000/api/dev/clock -H 'Content-Type: application/json' -d '{"action":"set","at":"2026-11-05T10:00:00+08:00"}'
echo
