# Configuration

Erid is configured with environment variables. With Docker Compose, put them in `.env` (start from `.env.example`). On Kubernetes, non-secret values go in the ConfigMap and secret ones in the `erid-secrets` Secret.

!!! tip "Use your browser's search"
    Press ++ctrl+f++ (or ++cmd+f++) to find a setting on this page, or use the site search at the top.

Booleans accept `1`/`true`/`yes`/`on` and `0`/`false`/`no`/`off`. Rate limits are written `<count>/<second|minute|hour>`; a count of `0` turns that limit off.

## Essentials

| Variable | Default | What it does |
| --- | --- | --- |
| `DATABASE_URL` | `postgresql+asyncpg://postgres:postgres@localhost:5432/erid` | Postgres connection (async driver URL). |
| `ERID_ENV` | `development` | `production` (or `prod`) refuses to start with unsafe settings and turns off silent fallbacks. |
| `CORS_ORIGINS` | localhost dashboard and API origins | Comma-separated origins allowed to call the API from a browser. Also used for the `/mcp` and WebSocket Origin checks. |
| `ERID_ADMIN_TOKEN` | *(empty)* | When set, creating a workspace requires `X-Admin-Token` with this value. Production requires at least 32 characters. |
| `ERID_JWT_PRIVATE_KEY` / `ERID_JWT_PUBLIC_KEY` | *(generated per process)* | Ed25519 PEM keypair that signs tokens. Required in production so every server accepts every token and tokens survive restarts. |
| `ERID_JWT_TTL_SECONDS` | `43200` (12 h) | Token lifetime. |

## Access control

| Variable | Default | What it does |
| --- | --- | --- |
| `ERID_ALLOW_OPEN_WORKSPACES` | `1` | Lets unknown slugs auto-create keyless workspaces (local development). Must be `0` in production. |
| `ERID_PUBLIC_WORKSPACE_DIRECTORY` | `1` | Lets anyone list workspace names. Set `0` to require the admin token. |
| `ERID_EXPOSE_DOCS` | on in development, off in production | Serves the built-in API explorer at `/docs`, `/redoc` and `/openapi.json`. |

## OAuth (social login)

| Variable | Default | What it does |
| --- | --- | --- |
| `ERID_SESSION_SECRET` | *(empty)* | Signs login state and invites. Social login is disabled until it's set (32+ characters in production). |
| `ERID_OAUTH_GOOGLE_CLIENT_ID` / `ERID_OAUTH_GOOGLE_CLIENT_SECRET` | *(empty)* | Enables Google login. |
| `ERID_OAUTH_GITHUB_CLIENT_ID` / `ERID_OAUTH_GITHUB_CLIENT_SECRET` | *(empty)* | Enables GitHub login. |
| `ERID_OAUTH_REDIRECT_BASE` | `http://localhost:8000` | Public URL of the API, used for provider callbacks. |
| `ERID_OAUTH_WEB_BASE` | `http://localhost:8080` | Public URL of the dashboard, where users land after login. |
| `ERID_OAUTH_INVITE_TTL_SECONDS` | `604800` (7 days) | How long an invite link stays valid. |

## Abuse protection and limits

| Variable | Default | What it does |
| --- | --- | --- |
| `ERID_RATE_LIMITS` | `1` | Master switch for rate limiting. Must stay on in production. |
| `ERID_RATE_LIMIT_AUTH` | `30/minute` | Login, provisioning and OAuth attempts per client IP, shared across servers. |
| `ERID_RATE_LIMIT_AUTH_FAILURES` | `20/minute` | Wrong credentials per client IP before it's locked out for the rest of the window. |
| `ERID_RATE_LIMIT_API` | `1200/minute` | Requests per credential per server. |
| `ERID_MAX_BODY_BYTES` | `1048576` (1 MiB) | Largest request body (413 above). |
| `ERID_REQUEST_TIMEOUT_SECONDS` | `30` | Longest HTTP request before a 504 (`0` disables). WebSockets are exempt. |
| `ERID_SECRET_SCANNING` | `redact` | `redact`, `reject` or `off`. See [Secret scanning](../security.md#secret-scanning). |
| `ERID_AUDIT_RETENTION_DAYS` | `90` | How long audit events are kept. |

## Capacity and scaling

| Variable | Default | What it does |
| --- | --- | --- |
| `ERID_MAX_INFLIGHT_REQUESTS` | `256` | Concurrent requests per server before it answers `503 Retry-After` (`0` disables). |
| `ERID_MAX_WEBSOCKETS` | `2000` | Open live connections per server before new ones are refused (close code 1013). |
| `ERID_API_REPLICAS` | `2` | Number of API servers in the production Compose setup. |
| `ERID_RUN_MIGRATIONS` | `1` | Run database migrations at startup (safe with many servers). Set `0` if you run `python -m app.migrate` separately. |
| `EVENT_BUS_BACKEND` | `auto` | `postgres` (live updates across servers) or `memory` (single process). `auto` picks Postgres when `DATABASE_URL` is Postgres. |
| `ERID_EVENT_RETENTION_HOURS` | `72` | How far back a reconnecting client can replay missed events. |

## Database

| Variable | Default | What it does |
| --- | --- | --- |
| `ERID_DB_POOL_SIZE` | `10` | Connections kept open per server. |
| `ERID_DB_MAX_OVERFLOW` | `10` | Extra connections allowed under load, per server. |
| `ERID_DB_POOL_TIMEOUT` | `10` | Seconds to wait for a free connection. |
| `ERID_DB_POOL_RECYCLE` | `1800` | Seconds before a connection is replaced. |
| `ERID_DB_STATEMENT_TIMEOUT_MS` | `10000` | Cancels any query running longer than this. |
| `ERID_DB_LOCK_TIMEOUT_MS` | `5000` | Gives up waiting for a lock after this. |
| `ERID_DB_IDLE_IN_TRANSACTION_TIMEOUT_MS` | `60000` | Ends a session left idle inside a transaction. |
| `ERID_DB_PGBOUNCER` | `0` | Set `1` when `DATABASE_URL` goes through PgBouncer in transaction mode. The three timeouts above are then set on the database role instead. |
| `ERID_DIRECT_DATABASE_URL` | `DATABASE_URL` | Direct (non-PgBouncer) connection for live updates and migrations. |
| `ERID_SKIP_MIGRATIONS` | *(empty)* | `1` creates tables directly instead of migrating. Tests only. |

## Logging and monitoring

| Variable | Default | What it does |
| --- | --- | --- |
| `ERID_LOG_FORMAT` | `text` | `json` for one JSON object per line. |
| `ERID_LOG_LEVEL` | `info` | `debug`, `info`, `warning` or `error`. |
| `ERID_ACCESS_LOG` | `1` | One line per request (never with the query string). |
| `ERID_METRICS_TOKEN` | *(empty)* | When set, `/metrics` requires `Authorization: Bearer <token>`. |
| `FORWARDED_ALLOW_IPS` | `127.0.0.1` | Proxies whose `X-Forwarded-For` is trusted for the client address (read by uvicorn). The production setups set it. |

## Backups (production Compose)

| Variable | Default | What it does |
| --- | --- | --- |
| `BACKUP_INTERVAL_HOURS` | `24` | Time between backups. |
| `BACKUP_KEEP_DAYS` | `7` | Backups older than this are deleted. |

## Production Compose only

| Variable | Default | What it does |
| --- | --- | --- |
| `ERID_DOMAIN` | *(required)* | Your domain; Caddy gets its certificate. |
| `POSTGRES_PASSWORD` | *(required)* | Database password (applied when the volume is first created). |

## Other

| Variable | Default | What it does |
| --- | --- | --- |
| `FRONTEND_DIST_DIR` | *(empty)* | Folder with a built dashboard for the API to serve itself (optional). |

## Stdio MCP server, watcher and plugins

These configure the client-side tools in `mcp-server/`, not the API.

| Variable | What it does |
| --- | --- |
| `API_BASE` | The Erid server URL, e.g. `https://erid.example.com` |
| `WORKSPACE_SLUG` | Default workspace |
| `WORKSPACE_API_KEY` | Key to authenticate with |
| `WORKSPACE_TOKEN` | Token to authenticate with (instead of a key) |
| `WATCH_ROOT`, `WATCH_INTERVAL`, `PRESENCE_NAME` | File watcher settings; see [Editor plugins](../guides/editors.md#auto-presence-without-an-editor-plugin) |
