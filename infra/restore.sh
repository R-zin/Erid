#!/usr/bin/env bash
# Restore a backup made by the prod overlay's `backup` service.
#
#   ./infra/restore.sh                 # list available backups
#   ./infra/restore.sh erid-20261130T020000Z.dump
#
# Stops the API replicas (so nothing writes mid-restore), replaces the
# database contents with the dump, starts the API again and waits for it to
# be ready. Run from the repo root on the deploy host.
set -euo pipefail
cd "$(dirname "$0")/.."
COMPOSE=(docker compose -f docker-compose.yml -f docker-compose.prod.yml)

if [[ $# -eq 0 ]]; then
  "${COMPOSE[@]}" run --rm --no-deps --entrypoint sh backup -c 'ls -lh /backups'
  exit 0
fi
file="$1"
"${COMPOSE[@]}" run --rm --no-deps --entrypoint sh backup -c "test -f /backups/$file" \
  || { echo "no such backup: $file" >&2; exit 1; }

echo "==> Stopping API replicas"
"${COMPOSE[@]}" stop api
echo "==> Restoring $file"
"${COMPOSE[@]}" run --rm --no-deps --entrypoint sh backup -c \
  "pg_restore --clean --if-exists --no-owner --single-transaction -d \"\$PGDATABASE\" /backups/$file"
echo "==> Starting API replicas"
"${COMPOSE[@]}" up -d api
for _ in $(seq 1 60); do
  if "${COMPOSE[@]}" exec -T api python -c 'import urllib.request; urllib.request.urlopen("http://localhost:8000/ready")' 2>/dev/null; then
    echo "==> Restored $file; API is ready"
    exit 0
  fi
  sleep 2
done
echo "API did not become ready after the restore" >&2
exit 1
