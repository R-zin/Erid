# Backups and restore

## Docker Compose: built in

The production Compose setup includes a `backup` service:

- It takes a **compressed `pg_dump`** when it starts, then every 24 hours.
- Each dump is **checked** (`pg_restore --list` must read it) before it's kept, and a failed run leaves nothing behind.
- Dumps older than 7 days are deleted.
- Dumps live in the `backups` Docker volume.

| Setting (`.env`) | Default |
| --- | --- |
| `BACKUP_INTERVAL_HOURS` | `24` |
| `BACKUP_KEEP_DAYS` | `7` |

### Take a backup now

```bash
docker compose -f docker-compose.yml -f docker-compose.prod.yml exec backup sh /backup/backup.sh
# backup ok: /backups/erid-20261211T101500Z.dump (44K)
```

### Restore

```bash
./infra/restore.sh                                   # 1. list available backups
./infra/restore.sh erid-20261211T101500Z.dump        # 2. restore one
```

The restore script:

1. stops the API servers, so nothing writes mid-restore;
2. replaces the database contents in a single transaction, so it either fully succeeds or changes nothing;
3. starts the API again;
4. waits until it's ready.

!!! danger "Copy backups off the server"
    The `backups` volume lives on the same disk as the database. If the disk dies, both go. Copy it somewhere else, for example nightly with `restic`, `rsync` or your cloud's snapshot tool.

!!! tip "Test a restore before you need one"
    CI restores a backup on every change to prove the scripts work, but do one on your own server too. It's part of the [launch checklist](../deploy/launch-checklist.md).

## Kubernetes: use your database's backups

On Kubernetes, Erid expects a managed Postgres (RDS, Cloud SQL, Azure Database, Neon) or CloudNativePG. Use their **point-in-time recovery**, which can restore to any second rather than only the last dump. To take a one-off logical dump anyway:

```bash
# use the plain postgresql:// form of DATABASE_URL (without "+asyncpg")
pg_dump --format=custom "postgresql://erid:PASSWORD@your-postgres:5432/erid" > erid.dump
```

## What's in a backup

All workspaces, tasks, decisions, handoffs, actors (key hashes, never keys), file claims, the audit trail and the event history used for replay. Your `.env` secrets aren't included, so back those up separately, for example in your password manager.
