# Architecture

## The pieces

```mermaid
flowchart TB
    subgraph Clients
      AI[AI tools<br/>Claude Code · Cursor · Codex]
      STDIO[stdio MCP server<br/>mcp-server/]
      EXT[VS Code / Cursor extension<br/>editors/vscode]
      WEB[Web dashboard<br/>web/]
    end
    subgraph API["API server (api/), FastAPI"]
      MCP[/mcp endpoint/]
      REST[REST routes]
      WSR[WebSocket stream]
      SVC[services: one implementation<br/>of every operation]
      MCP --> SVC
      REST --> SVC
    end
    PG[(Postgres<br/>state · event outbox<br/>rate limits · audit)]
    AI -- MCP over HTTP --> MCP
    STDIO -- REST --> REST
    EXT -- bridge.py: REST + WS --> REST
    WEB -- REST + WS --> REST
    WEB --> WSR
    SVC --> PG
    PG -- LISTEN/NOTIFY --> WSR
```

| Folder | What lives there |
| --- | --- |
| `api/app/services/` | The business logic: tasks, decisions, handoffs, presence, claims, audit, events. REST routes and MCP tools are thin adapters over these, so both behave identically. |
| `api/app/api/routes/` | REST endpoints |
| `api/app/mcp_server.py` | MCP tools, resources and prompts served at `/mcp` |
| `api/app/core/` | Settings, authentication, rate limits, hardening middleware, logging, metrics, secret scanning |
| `api/migrations/` | Alembic database migrations |
| `api/openapi.json` | The committed API contract (regenerate with `uv run python scripts/export_openapi.py`) |
| `mcp-server/` | Stdio MCP server (same tools, over REST), the editor bridge and the file watcher |
| `editors/` | VS Code/Cursor extension, Claude Code plugin, JetBrains plugin |
| `web/` | React dashboard |
| `deploy/k8s/`, `docker-compose*.yml`, `infra/` | Deployment |

## How a write flows

1. A request arrives (REST or an MCP tool) and passes the middleware:
    - request ID;
    - Origin check;
    - load shedding;
    - body and NUL guards;
    - security headers;
    - timeout.
2. The caller's credential is resolved to a **principal** (workspace + role + permissions) and the required permission is checked. Rate limits apply here.
3. The service validates the input, runs secret scanning on free text, and writes the change **and its event** in one database transaction. On Postgres the event is announced with `NOTIFY` in that same transaction.
4. Postgres delivers the notification to every API server at commit. Each server forwards it to its own WebSocket subscribers.

Because the event is part of the transaction, there are no "phantom" events for changes that rolled back, and none are lost if a server crashes right after committing.

## Design decisions

| Decision | Why |
| --- | --- |
| Postgres `LISTEN/NOTIFY` instead of Redis | One fewer stateful service; events commit with their change. |
| MCP served by the API itself | Agents connect by URL; nothing to install per machine. |
| Advisory locks for migrations, claims and housekeeping | Safe with any number of servers, with no extra coordinator. |
| Rate limits in Postgres for login, in memory for everything else | Login limits must hold across servers; per-request database writes would slow general traffic. |
| Tokens bound to their key's fingerprint | Rotating a key revokes its tokens immediately, without a token denylist. |
