# Kubernetes (autoscaling)

`deploy/k8s/base` runs Erid on any Kubernetes cluster:

- API servers that **add and remove themselves with load** (2–8 pods);
- zero-downtime rolling upgrades;
- locked-down pods.

```mermaid
flowchart LR
    I[Ingress<br/>TLS] -- /api, /mcp --> S[api Service]
    I -- / --> WS[web Service]
    S --> P1[api pod]
    S --> P2[api pod]
    S --> P3[api pod …]
    H[HorizontalPodAutoscaler] -. scales 2–8 .-> P1
    P1 & P2 & P3 --> DB[(Managed Postgres)]
    P1 & P2 & P3 <-. live events .-> DB
```

## What you need

- A cluster with an ingress controller (the manifests assume **ingress-nginx**) and **cert-manager** for certificates.
- A Postgres database, ideally managed (RDS, Cloud SQL, Azure Database, Neon) or run with CloudNativePG. Erid doesn't run Postgres inside the cluster for you.
- The images. Pushing a version tag (`git tag v0.2.0 && git push origin v0.2.0`) makes the release workflow publish `ghcr.io/<owner>/erid-api` and `erid-web`. You can also build your own.

## Deploy in three steps

**1. Create the secrets.** Put these in a file named `erid-secrets.env` (never commit it):

```ini
DATABASE_URL=postgresql+asyncpg://erid:PASSWORD@your-postgres:5432/erid
ERID_ADMIN_TOKEN=...            # openssl rand -hex 32
ERID_SESSION_SECRET=...         # openssl rand -hex 32
ERID_METRICS_TOKEN=...          # openssl rand -hex 32
ERID_JWT_PRIVATE_KEY=...        # see "Docker Compose → Configure" for the openssl commands
ERID_JWT_PUBLIC_KEY=...
CORS_ORIGINS=https://erid.example.com
ERID_OAUTH_REDIRECT_BASE=https://erid.example.com
ERID_OAUTH_WEB_BASE=https://erid.example.com
```

```bash
kubectl create namespace erid
kubectl -n erid create secret generic erid-secrets --from-env-file=erid-secrets.env
```

**2. Set your domain** in `deploy/k8s/base/ingress.yaml`, and your image names in `deploy/k8s/base/kustomization.yaml`.

**3. Apply:**

```bash
kubectl apply -k deploy/k8s/base
kubectl -n erid rollout status deploy/api
```

??? failure "Pods start but never become ready"
    `kubectl -n erid logs deploy/api`. Production mode refuses unsafe settings and lists them. `/ready` also stays red if the database or the live-event connection is unreachable; check `DATABASE_URL` and your network policies.

## How autoscaling behaves

| Piece | Behaviour |
| --- | --- |
| **HorizontalPodAutoscaler** | 2–8 API pods, scaling on CPU (70% of requests) and memory (80%). It adds pods fast (up to 2× every 30s) and removes them slowly (1 per minute after 5 calm minutes), because every removal makes WebSocket clients reconnect. |
| **Readiness** | A pod only gets traffic while `/ready` passes: database reachable and live-event connection up. |
| **Load shedding** | Past 200 concurrent requests a pod answers `503 Retry-After: 1` instead of slowing to a crawl, buying time for new pods. |
| **Rolling upgrades** | New pods start before old ones stop. Old pods drain for up to 35 s and close WebSockets with code 1012, so clients reconnect elsewhere and replay what they missed. |
| **Disruption budget** | At least one API pod stays up during node drains and cluster upgrades. |
| **Migrations** | Run automatically at pod start. A database lock makes sure only one pod migrates. To migrate once per release instead, see `deploy/k8s/optional/migrate-job.yaml`. |

### Scale on real load, not just CPU

Agents hold connections open and send many small requests, so CPU can lag behind real demand. With Prometheus and prometheus-adapter installed, apply `deploy/k8s/optional/api-hpa-custom-metrics.yaml` to also scale on in-flight requests and open WebSockets per pod.

### Database connections

Each pod uses up to 11 connections (pool 5 + overflow 5 + 1 for live events). Eight pods use 88, under Postgres's default limit of 100. To go beyond 8 pods:

1. Put **PgBouncer** (transaction mode) in front of Postgres.
2. Set `ERID_DB_PGBOUNCER=1`.
3. Point `ERID_DIRECT_DATABASE_URL` at Postgres itself.
4. Raise `maxReplicas`.

## Security in the cluster

- **Pods:** non-root, read-only filesystem, all capabilities dropped, seccomp on. The namespace enforces the `restricted` Pod Security Standard.
- **Network policies:** only the ingress controller, the dashboard and Prometheus can reach the API.
- **Ingress:** `/metrics`, `/ready` and `/docs` aren't exposed. It also adds a per-IP rate limit and a 1 MB body limit.

## Monitoring

`deploy/k8s/optional/servicemonitor.yaml` configures Prometheus Operator scraping. Which metrics to alert on is in [Monitoring and logs](../operate/monitoring.md).
