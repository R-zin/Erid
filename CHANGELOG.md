# Changelog

## v0.2.0: production readiness

Full details: the Deploy, Operate and Security sections of the documentation (`docs/`).

### Scaling and autoscaling
- Stateless API replicas: Alembic serialized by an advisory lock (concurrent
  boots crashed 4 of 6 before), `ERID_RUN_MIGRATIONS` + `python -m app.migrate`,
  configurable connection pool, PgBouncer support (`ERID_DB_PGBOUNCER`,
  `ERID_DIRECT_DATABASE_URL`).
- `/ready` (database + LISTEN connection) beside `/health`; Prometheus `/metrics`.
- Load shedding (`ERID_MAX_INFLIGHT_REQUESTS`, `ERID_MAX_WEBSOCKETS`); graceful
  shutdown closes WebSockets with 1012.
- Production mode never silently falls back to an in-process event bus.
- Kubernetes manifests with HPA, PDB, probes, NetworkPolicies and restricted Pod
  Security; Compose prod overlay runs N replicas behind Caddy; image release
  workflow to GHCR.

### Security
- Rate limits shared across replicas for auth-sensitive routes, per credential
  elsewhere; brute-force lockout; audit trail (`GET /workspaces/{slug}/audit`).
- `ERID_ENV=production` refuses unsafe configuration; docs off in production.
- Security headers, Origin checks on `/mcp` and WebSockets, request body limit,
  credential redaction in access logs, non-root containers.
- Workspace-key JWTs are bound to the key and workspace (rotation now revokes them).

### Features
- File claims: advisory, TTL'd, exclusive/shared leases on paths and globs, with
  conflict reporting (REST + MCP `claim_files`, `release_files`, `list_claims`,
  `check_files`).
- Secret scanning on writes (`ERID_SECRET_SCANNING=redact|reject|off`).
- `GET /tasks` is paginated.

### Fixed
- 500s on over-long fields, NUL characters, lone surrogates and huge offsets;
  MCP errors leaking database internals.
- 24 known vulnerabilities in dependencies: certifi 2026.11.20, cryptography
  50.0.2, mcp 1.30.0, pyjwt 2.15.1. The API image now installs the hash-pinned
  `api/requirements.lock` (exported from `uv.lock`) instead of open-ended ranges.

### Testing
- API and MCP fuzzing, Hypothesis properties, migration/model drift and
  round-trip, multi-process cluster tests, deployment manifest checks, load test
  script; CI adds a load smoke, dependency audits, kubeconform and a production
  Compose run with 3 replicas.

### Production hardening, round 2

- **Bug: app logging was silently disabled after startup migrations.**
  Alembic's `fileConfig` defaults to `disable_existing_loggers=True`, which
  muted every app logger (event-bus warnings, housekeeping errors, the audit
  mirror) for the life of each production process. Fixed, with a regression
  test.
- **Request IDs and logs:**
  - `X-Request-ID` on every request, in logs and in audit events.
  - JSON logs (`ERID_LOG_FORMAT=json`).
  - An access log that never records query strings, so `?api_key=` stays out
    of logs; uvicorn's own access log is off in the image.
- **Timeouts:**
  - Database `statement_timeout`, `lock_timeout` and
    `idle_in_transaction_session_timeout` on every connection.
  - HTTP requests time out with a 504 after 30s.
  - Database timeouts return 504; other database errors return an opaque 500.
- **Key rotation:** actors rotate their own key
  (`/actors/me/rotate-key`), and admins rotate any actor's. Rotation revokes
  every token minted from the old key.
- **Backups:** scheduled, verified `pg_dump` backups in the production Compose
  setup, plus `infra/restore.sh`. CI runs a backup, deletes data, restores it
  and checks it's back.
- **Supply chain:**
  - vite 6.4.6, vitest 4.1.12, and overrides for `nanoid` and
    `source-map-js`: the dashboard's npm audit is clean (it had 5, 3 high).
  - Dependabot (uv, npm, Actions, Docker).
  - A Trivy scan of both images in CI.
  - Images apply OS security updates at build time.

### Documentation
- A documentation site (MkDocs Material) for people new to Erid: a 5-minute
  quickstart, setup tabs for Claude Code, Cursor, VS Code and Codex, guides,
  deploy and operate runbooks, troubleshooting by symptom, and a reference for
  every setting, MCP tool and event.
- An interactive API explorer built from `api/openapi.json`.
- Published to GitHub Pages from `main` by `.github/workflows/docs.yml`; CI
  builds it with `--strict` and `tests/test_docs.py` keeps the references
  complete.
- The README is now a short entry point that links into the site.

## v0.1.0: soft launch

First tagged release, for an invite-only hosted beta.

### Highlights
- A shared, real-time context server for AI coding tools: tasks, decisions, handoffs and
  presence, shared across Claude Code, Cursor and Codex CLI.
- MCP over Streamable HTTP at `/mcp`, plus a stdio bridge for clients that can't speak HTTP.
- A REST API, a replayable WebSocket event stream (`/ws?since=`) and Postgres LISTEN/NOTIFY
  fan-out across API instances.
- A React dashboard, a VS Code/Cursor extension and a Claude Code plugin.
- Auth: workspace keys, per-actor keys with fine-grained permissions, Ed25519 JWTs, and
  Google/GitHub OAuth with invitations.

### Added for launch
- `docker-compose.prod.yml` + `infra/Caddyfile`: HTTPS via Caddy, closed mode by default,
  required secrets, and a named Postgres volume. `ERID_ENV=prod ./infra/deploy.sh` uses it.
- `ERID_ADMIN_TOKEN`: when set, `POST /api/workspaces` requires `X-Admin-Token`.
- `ERID_PUBLIC_WORKSPACE_DIRECTORY`: set it to `0` to hide the anonymous workspace listing.
- Startup warnings for dev-only settings (open workspaces, no admin token, ephemeral JWT keys).
- `docs/softlaunch.md`: launch checklist, onboarding steps and invite copy.
