# Troubleshooting

Find your symptom below. When reporting a problem, include the response's `X-Request-ID` header: it finds the matching log lines on every server.

## Starting up

??? failure "`refusing to start with ERID_ENV=production and an unsafe configuration`"
    Production mode checks your settings at startup. The message lists each problem; fix them in `.env` (Compose) or the `erid-secrets` Secret (Kubernetes). The usual ones:

    - `ERID_ADMIN_TOKEN` is missing or shorter than 32 characters: generate it with `openssl rand -hex 32`.
    - The JWT keypair is missing: see [Docker Compose → Configure](../deploy/compose.md#2-configure).
    - `ERID_ALLOW_OPEN_WORKSPACES` is on: remove it, or set it to `0`.

??? failure "`event bus: Postgres LISTEN connection unavailable`"
    In production a server refuses to start without the connection that carries live updates between servers. Check that `DATABASE_URL` (or `ERID_DIRECT_DATABASE_URL` if you use PgBouncer) points straight at Postgres and is reachable.

??? failure "`/ready` returns 503"
    The body says which check failed. `database` means Postgres is unreachable; `event_bus` means the live-update connection dropped. It reconnects automatically within a few seconds; if it stays red, check the network to Postgres.

## Calling the API or MCP

| Status | Meaning | Fix |
| --- | --- | --- |
| **401** missing credentials | No key or token was sent | Add `X-API-Key: <key>` or `Authorization: Bearer <token>` |
| **401** admin token required | Creating a workspace needs the operator token | Add `X-Admin-Token: $ERID_ADMIN_TOKEN` |
| **403** invalid credentials | Wrong key, a key for another workspace, or a rotated or revoked key | Check the workspace slug; ask an admin for a new key |
| **403** lacks permission | The key's role can't do this | Use a key with the right role ([roles](../guides/access.md)) |
| **403** origin not allowed | A browser page on an unlisted origin called `/mcp` or a WebSocket | Add the origin to `CORS_ORIGINS` |
| **404** workspace not found | The slug doesn't exist (production never auto-creates) | Create it: `POST /api/workspaces?slug=…` |
| **413** body too large | Request body over 1 MiB | Send less, or raise `ERID_MAX_BODY_BYTES` |
| **422** | Invalid input. The response lists which field and why, never echoing your value back. | Fix the field; text fields max out at 16k characters |
| **422** looks like it contains credentials | Secret scanning is in `reject` mode | Remove the secret from the text |
| **429** | A rate limit, or too many wrong keys from your address | Wait for `Retry-After` seconds |
| **503** server busy | That server is saturated | Retry after `Retry-After`; add capacity ([Scaling](scaling.md)) |
| **504** | The request or a database query took too long | Retry; if it recurs, check slow queries and `erid_timeouts_total` |

## Live updates

??? question "The dashboard doesn't update live"
    - Open the browser console. A WebSocket closed with **1008** means the key is wrong or the origin isn't allowed; **1013** means the server is at its WebSocket limit.
    - Behind a proxy, make sure it passes WebSocket upgrades and allows long-lived connections. The provided Caddy and Ingress configs do.

??? question "After a long disconnect, the dashboard reloads everything"
    That's expected. On reconnect, a client replays what it missed (`?since=<seq>`). If it was away longer than the event history covers (72 hours by default, `ERID_EVENT_RETENTION_HOURS`) or more than 500 events behind, the server says so, and the client reloads a fresh snapshot instead.

## Logs

??? question "I can't find a request in the logs"
    Search for its `X-Request-ID`. Health checks aren't logged, and query strings are deliberately left out of the access log. In Kubernetes, logs are JSON; filter on `request_id`.
