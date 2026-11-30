#!/bin/sh
# One Postgres backup: custom-format pg_dump, verified readable, then old
# dumps pruned. Runs inside the `backup` service (postgres image) of the prod
# compose overlay, or anywhere with pg_dump and the PG* env vars set.
#   PGHOST (postgres) PGUSER (postgres) PGPASSWORD PGDATABASE (erid)
#   BACKUP_DIR (/backups) BACKUP_KEEP_DAYS (7)
set -eu
: "${PGHOST:=postgres}" "${PGUSER:=postgres}" "${PGDATABASE:=erid}"
: "${BACKUP_DIR:=/backups}" "${BACKUP_KEEP_DAYS:=7}"
export PGHOST PGUSER PGDATABASE

ts=$(date -u +%Y%m%dT%H%M%SZ)
out="$BACKUP_DIR/erid-$ts.dump"
mkdir -p "$BACKUP_DIR"
trap 'rm -f "$out.partial"' EXIT  # never leave a half-written dump behind
pg_dump --format=custom --compress=6 --file="$out.partial"
# A dump that can't be listed can't be restored: fail loudly, keep nothing.
pg_restore --list "$out.partial" > /dev/null
mv "$out.partial" "$out"
find "$BACKUP_DIR" -name 'erid-*.dump' -type f -mtime +"$BACKUP_KEEP_DAYS" -delete
find "$BACKUP_DIR" -name 'erid-*.dump.partial' -type f -mmin +60 -delete
echo "backup ok: $out ($(du -h "$out" | cut -f1))"
