# Docker Compose (single server)

The production Compose setup runs everything a team needs on one server:

- **HTTPS**, certificates included;
- several **API servers** behind a load balancer;
- **Postgres** with **scheduled backups**;
- the **dashboard**.

```mermaid
flowchart LR
    U[Agents & browsers] -- HTTPS :443 --> C[Caddy<br/>TLS + load balancer]
    C -- /api, /mcp --> A1[API]
    C --> A2[API]
    C -- everything else --> W[Dashboard]
    A1 --> P[(Postgres)]
    A2 --> P
    B[Backup<br/>every 24h] --> P
```

## 1. Prepare the server

- Linux with Docker and the Compose plugin.
- Ports **80** and **443** open to the internet. Caddy needs both to get certificates.
- A DNS A/AAAA record for your domain pointing at the server.

## 2. Configure

```bash
git clone https://github.com/R-zin/Erid.git && cd Erid
cp .env.example .env
```

Edit `.env`. These are required; everything else has a safe default.

| Setting | How to get it |
| --- | --- |
| `ERID_ENV=prod` | Selects the production setup |
| `ERID_DOMAIN` | Your domain, e.g. `erid.example.com` |
| `POSTGRES_PASSWORD` | `openssl rand -hex 32` |
| `ERID_ADMIN_TOKEN` | `openssl rand -hex 32`. Only the holder can create workspaces. |
| `ERID_JWT_PRIVATE_KEY` / `ERID_JWT_PUBLIC_KEY` | See below |
| `ERID_SESSION_SECRET` | `openssl rand -hex 32`. Needed only for Google/GitHub login. |

Generate the token-signing keypair:

```bash
openssl genpkey -algorithm ed25519 -out jwt_private.pem
openssl pkey -in jwt_private.pem -pubout -out jwt_public.pem
# paste each PEM into .env as a single line with \n between lines
```

## 3. Deploy

```bash
./infra/deploy.sh
```

It pulls the latest code, builds the images, starts everything and waits until the API is healthy. Re-run it to upgrade.

!!! warning "If the API won't start"
    Production mode refuses to run with unsafe settings. Run `docker compose -f docker-compose.yml -f docker-compose.prod.yml logs api`. The first lines list exactly what to fix.

## 4. Create your first workspace

```bash
curl -s -X POST "https://$ERID_DOMAIN/api/workspaces?slug=acme" -H "X-Admin-Token: $ERID_ADMIN_TOKEN"
```

Share the returned key privately (a password-manager share, not email), then connect tools as in [Connect your AI tool](../getting-started/connect.md), using `https://$ERID_DOMAIN/mcp`.

## Day-to-day

| Task | Command |
| --- | --- |
| Upgrade | `git pull && ./infra/deploy.sh` (or just `./infra/deploy.sh`) |
| Change the number of API servers | Set `ERID_API_REPLICAS` in `.env`, re-run `./infra/deploy.sh` |
| See logs | `docker compose -f docker-compose.yml -f docker-compose.prod.yml logs -f api` |
| Back up now | `docker compose -f docker-compose.yml -f docker-compose.prod.yml exec backup sh /backup/backup.sh` |
| Restore | `./infra/restore.sh` (lists backups), then `./infra/restore.sh <file>`. See [Backups](../operate/backups.md). |

## What's included

- **Caddy** gets and renews certificates. It sends `/api` and `/mcp` to the API servers and everything else to the dashboard; `/metrics`, `/ready` and `/docs` stay internal.
- The **API servers** and the dashboard aren't reachable directly; only ports 80 and 443 are open. Postgres listens only on the internal network.
- If an API server is down or restarting, Caddy retries another one, so upgrades and crashes don't drop requests.
- **Backups** run daily, are checked for readability, and are kept for 7 days. Copy them off the server too.
