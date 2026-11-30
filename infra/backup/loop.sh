#!/bin/sh
# Entrypoint of the `backup` service: one backup at start, then every
# BACKUP_INTERVAL_HOURS (24). A failed backup is logged and retried next round.
set -u
interval=$(( ${BACKUP_INTERVAL_HOURS:-24} * 3600 ))
until pg_isready -q -h "${PGHOST:-postgres}" -U "${PGUSER:-postgres}"; do sleep 2; done
while true; do
  /backup/backup.sh || echo "backup FAILED at $(date -u +%FT%TZ)" >&2
  sleep "$interval"
done
