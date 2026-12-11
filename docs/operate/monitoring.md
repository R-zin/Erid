# Monitoring and logs

## Health checks

| Endpoint | Answers | Use it for |
| --- | --- | --- |
| `GET /health` | `{"status":"ok"}` while the process is up. Never checks dependencies. | Liveness probes and uptime pingers |
| `GET /ready` | `200` when the database answers **and** this server's live-event connection is up; otherwise `503` with which check failed | Readiness probes and load balancers |

```bash
curl -s https://erid.example.com/health
curl -s http://api-host:8000/ready
# {"status":"ready","checks":{"database":"ok","event_bus":"ok"}}
```

## Metrics (Prometheus)

`GET /metrics` serves Prometheus metrics. Protect it with `ERID_METRICS_TOKEN` (scrape with `Authorization: Bearer <token>`) and keep it off the public internet; the provided Caddy and Ingress configs don't expose it.

| Metric | What it tells you |
| --- | --- |
| `erid_http_requests_total{method,route,status}` | Traffic and error rates per endpoint |
| `erid_http_request_duration_seconds` | Latency histogram per endpoint |
| `erid_http_inflight_requests` | Concurrent requests on this server |
| `erid_websocket_connections` | Open live-update connections |
| `erid_load_shed_total{kind}` | Requests turned away because the server was saturated |
| `erid_rate_limited_total{scope}` | Requests rejected by a rate limit |
| `erid_auth_failures_total` | Rejected credentials |
| `erid_timeouts_total{kind}` | Requests or queries cut off by a timeout |
| `erid_secrets_found_total{rule}` | Credentials caught by secret scanning |
| `erid_events_emitted_total{type}` | Workspace activity |
| `erid_db_pool_connections_in_use` | Database connections in use |
| `erid_event_bus_connected` | `1` while live events can reach this server |

### Alerts worth setting

| Alert when | Probably means |
| --- | --- |
| `erid_event_bus_connected == 0` for > 1 min | Live updates are broken on that server |
| `rate(erid_load_shed_total[5m]) > 0` | Servers are saturated: add capacity |
| `histogram_quantile(0.95, sum by (le) (rate(erid_http_request_duration_seconds_bucket[5m]))) > 0.5` | Things are getting slow |
| `rate(erid_http_requests_total{status=~"5.."}[5m]) > 0` | Server errors; check the logs |
| `rate(erid_auth_failures_total[5m])` spikes | Someone is guessing keys |
| `rate(erid_timeouts_total{kind="database"}[5m]) > 0` | Slow queries or lock contention |

## Logs

**Request IDs.** Every response carries an `X-Request-ID` header, and the same ID appears on every log line and audit entry for that request. When someone reports a problem, ask for the ID and search all servers' logs for it. If your load balancer already sets `X-Request-ID`, Erid keeps it.

**Formats.** `ERID_LOG_FORMAT=text` (default) is for reading; `json` emits one object per line for log pipelines (Loki, CloudWatch, Datadog, ELK). Kubernetes uses JSON.

=== "text"

    ```text
    2026-12-11 10:15:02,114 INFO context_hub.access [9f2c…] GET /api/workspaces/acme/tasks -> 200 in 12.4ms
    ```

=== "json"

    ```json
    {"ts": "2026-12-11T10:15:02.114+00:00", "level": "info", "logger": "context_hub.access",
     "message": "GET /api/workspaces/acme/tasks -> 200 in 12.4ms", "request_id": "9f2c…",
     "method": "GET", "route": "/api/workspaces/{slug}/tasks", "status": 200, "duration_ms": 12.4,
     "client": "203.0.113.7"}
    ```

**The access log** records one line per request: method, path, route, status, duration, client and request ID. It never records the query string, so keys passed as `?api_key=` stay out of your logs. Health checks aren't logged. Turn it off with `ERID_ACCESS_LOG=0`.

**The audit trail** of security events is queryable per workspace. See [Security → Audit trail](../security.md#audit-trail).
