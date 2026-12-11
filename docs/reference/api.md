# API explorer

Every REST endpoint, generated from the API's own OpenAPI contract (`api/openapi.json`, kept in sync with the code by a test). Expand an endpoint to see its parameters, request body and responses.

## Try requests against your server

1. Pick a server in the **Servers** dropdown below: your local Erid (`http://localhost:8000`) or your deployment (edit the host).
2. Click **Authorize** and paste a key into **APIKeyHeader**, or a token into **HTTPBearer**.
3. Open an endpoint, click **Try it out**, fill in the `slug` and any fields, then **Execute**.

!!! note "Your server must allow this page's origin"
    The browser calls your server directly, so its `CORS_ORIGINS` must include this site's address. For local experiments it's often simpler to use the same explorer built into your own server, at **`http://localhost:8000/docs`** (on by default in development; `ERID_EXPOSE_DOCS=1` in production).

<swagger-ui src="openapi.json"/>

## At a glance

All paths below are under `/api` unless noted. `{slug}` is the workspace.

| Area | Endpoints |
| --- | --- |
| Health | `GET /health` (liveness), `GET /ready` (readiness), `GET /metrics` (Prometheus); none under `/api` |
| Workspaces | `POST /workspaces?slug=`, `GET /workspaces`, `DELETE /workspaces/{slug}`, `POST /workspaces/{slug}/secure`, `POST /workspaces/{slug}/rotate-key` |
| Context | `GET /workspaces/{slug}/summary`, `GET /workspaces/{slug}/search?q=` |
| Tasks | `GET`, `POST /workspaces/{slug}/tasks`; `PUT`, `DELETE …/tasks/{id}`; `GET …/tasks/{id}/decisions`, `…/tasks/{id}/handoffs` |
| Decisions | `GET`, `POST /workspaces/{slug}/decisions`; `DELETE …/decisions/{id}` |
| Handoffs | `GET`, `POST /workspaces/{slug}/handoffs`; `GET`, `DELETE …/handoffs/{id}`; `POST …/{id}/acknowledge`, `…/{id}/resolve` |
| Presence | `GET`, `POST /workspaces/{slug}/presence` |
| File claims | `GET`, `POST /workspaces/{slug}/claims`; `POST …/claims/check`, `…/claims/release`; `DELETE …/claims/{id}` |
| Access | `POST`, `GET /workspaces/{slug}/actors`; `DELETE …/actors/{id}`; `POST …/actors/me/rotate-key`, `…/actors/{id}/rotate-key`, `…/actors/{id}/oauth-invite`; `POST /workspaces/{slug}/token` |
| Audit | `GET /workspaces/{slug}/audit` (admins) |
| Social login | `GET /auth/{provider}/login`, `GET /auth/{provider}/callback` |
| Live stream | `WS /workspaces/{slug}/ws` (see [Real-time events](events.md)) |
| MCP | `POST /mcp`, not under `/api` (see [MCP tools](mcp-tools.md)) |

## Authenticating

| How | Header |
| --- | --- |
| Owner or actor key | `X-API-Key: <key>` |
| Token | `Authorization: Bearer <token>` |
| Operator (create workspaces) | `X-Admin-Token: <ERID_ADMIN_TOKEN>` |
| Metrics scraper | `Authorization: Bearer <ERID_METRICS_TOKEN>` |

Errors are JSON, `{"detail": …}`. Every response includes an `X-Request-ID`. Status codes are explained in [Troubleshooting](../operate/troubleshooting.md#calling-the-api-or-mcp).
