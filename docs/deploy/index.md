# Choosing a setup

| | **Local** | **Docker Compose** | **Kubernetes** |
| --- | --- | --- | --- |
| For | Trying it, developing | A team on one server | Many teams, high availability |
| Command | `docker compose up -d` | `./infra/deploy.sh` | `kubectl apply -k deploy/k8s/base` |
| HTTPS | — | Automatic (Caddy + Let's Encrypt) | Your ingress + cert-manager |
| API servers | 1 | 2 by default, change with `ERID_API_REPLICAS` | 2–8, **autoscaled** |
| Backups | — | Built in, scheduled and verified | Your managed Postgres |
| Security defaults | Relaxed (open workspaces) | Production mode | Production mode |
| Guide | [Quickstart](../getting-started/quickstart.md) | [Docker Compose](compose.md) | [Kubernetes](kubernetes.md) |

```mermaid
flowchart TD
    Q1{Just trying it<br/>on your machine?} -- yes --> L[Local quickstart]
    Q1 -- no --> Q2{Need autoscaling or<br/>zero-downtime upgrades?}
    Q2 -- no --> C[Docker Compose on one server]
    Q2 -- yes --> K[Kubernetes]
```

!!! tip "Start simple"
    A single server with Docker Compose comfortably serves a team of agents (one API server handles roughly 150 requests per second; see [Scaling](../operate/scaling.md)). Move to Kubernetes when you need more, or when you already run a cluster.

Whichever you choose, finish with the [launch checklist](launch-checklist.md).
