# Scaling and performance

## How Erid scales

Erid's API servers keep no state of their own: everything lives in Postgres. You can run as many as you like behind a load balancer, and any server can answer any request.

```mermaid
sequenceDiagram
    participant Agent
    participant A as API server A
    participant DB as Postgres
    participant B as API server B
    participant Dash as Dashboard (connected to B)
    Agent->>A: create_decision(...)
    A->>DB: save + NOTIFY (same transaction)
    DB-->>A: NOTIFY
    DB-->>B: NOTIFY
    B-->>Dash: decision_created (live)
```

- **Live updates across servers.** Every change is announced through Postgres `LISTEN/NOTIFY`, so a dashboard connected to server B sees a write made through server A instantly. There's no extra message broker.
- **No lost events.** The event is saved in the same database transaction as the change. A client that reconnects with `?since=<seq>` replays everything it missed.
- **Safe startup.** Many servers can start at once; a database lock ensures only one runs migrations.
- **Graceful when overloaded.** Past `ERID_MAX_INFLIGHT_REQUESTS` (256) concurrent requests, a server answers `503 Retry-After: 1` immediately rather than slowing everyone down. Probes are never turned away.
- **Graceful when stopping.** A stopping server finishes in-flight requests and asks WebSocket clients to reconnect elsewhere (close code 1012).

## How much capacity do I need?

Measured with `scripts/loadtest.py` on a single 4-core VM that also ran Postgres and the load generators. Each simulated agent mixes reads (summary, tasks, search), presence heartbeats, writes (tasks, decisions) and file claims.

| Scenario | Successful req/s | p50 | p95 | p99 | Errors | Live events delivered |
| --- | --- | --- | --- | --- | --- | --- |
| 60 agents, 1 server | 175 | 289 ms | 943 ms | 1.49 s | 0 | 100% |
| 60 agents, 3 servers | 279 | 170 ms | 577 ms | 798 ms | 0 | 100% |
| 150 agents, 1 server, no load shedding | 194 | 739 ms | 2.42 s | 3.82 s | 0 | 100% |
| 150 agents, 1 server, shedding at 24 in flight | 163 (+11.5k fast 503s) | 270 ms | 762 ms | 1.23 s | 3 in 14.8k | 100% |

**Rule of thumb:** plan about **150 requests per second per API server** (≈ 1 vCPU), and add servers beyond that. Three servers cut slow-request latency in half even on shared hardware. Turning excess load away kept the accepted requests about 3× faster under overload.

Run the load test against your own setup:

```bash
uv run python scripts/loadtest.py --urls https://erid.example.com \
  --workspaces 10 --agents-per-workspace 5 --duration 60 --admin-token "$ERID_ADMIN_TOKEN"
```

## Knobs

| Setting | Default | Raise it when |
| --- | --- | --- |
| `ERID_API_REPLICAS` (Compose) / HPA `maxReplicas` (Kubernetes) | 2 / 8 | Sustained CPU is high or `erid_load_shed_total` grows |
| `ERID_MAX_INFLIGHT_REQUESTS` | 256 | Servers shed load while CPU is still low |
| `ERID_MAX_WEBSOCKETS` | 2000 | You have many dashboards or editors open per server |
| `ERID_DB_POOL_SIZE` + `ERID_DB_MAX_OVERFLOW` | 10 + 10 | `erid_db_pool_connections_in_use` sits at the maximum |

!!! warning "Watch the database connection budget"
    servers × (pool + overflow + 1) must stay below Postgres's `max_connections` (100 by default). To go further, add PgBouncer; see [Kubernetes → Database connections](../deploy/kubernetes.md#database-connections).
