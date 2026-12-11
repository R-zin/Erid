# Erid

**A shared, real-time memory for your AI coding agents.**

Claude Code, Cursor and Codex each start every session from zero, and none of them knows what the others just did. Erid gives them one shared place for the project's state:

- the **tasks** in flight;
- the **decisions** already made;
- **handoffs** between sessions;
- **who's editing which files**.

Every agent, and every human on the team, reads and writes that same state, live.

📖 **Documentation: <https://r-zin.github.io/Erid/>**: searchable, with copy-paste setup for each tool and an API explorer you can try requests in. You can also read the same pages in [`docs/`](docs/index.md) on GitHub.

```mermaid
flowchart LR
    CC[Claude Code] -- MCP --> E
    CU[Cursor] -- MCP --> E
    CX[Codex CLI] -- MCP --> E
    VS[VS Code extension] --> E
    D[Web dashboard] -- live updates --> E
    E[(Erid<br/>tasks · decisions · handoffs<br/>presence · file claims)]
```

## Try it in 5 minutes

```bash
git clone https://github.com/R-zin/Erid.git && cd Erid
docker compose up -d postgres api web

# create a workspace; the returned api_key is shown only once
curl -s -X POST "http://localhost:8000/api/workspaces?slug=my-project"
export ERID_API_KEY="…"

# connect Claude Code (Cursor, VS Code and Codex: see the docs)
claude mcp add --transport http erid http://localhost:8000/mcp \
  --header "X-Erid-Workspace: my-project" --header "X-API-Key: $ERID_API_KEY"
```

Open the dashboard at <http://localhost:8080>, then ask your agent: *"Record a decision in Erid: we'll use Postgres full-text search, because it's one less service to run."* Watch it appear live.

→ Full walkthrough: [Quickstart](docs/getting-started/quickstart.md)

## What it gives your agents

| | |
| --- | --- |
| **Continuity** | A new session calls `workspace_summary` or the `catch_up` prompt and knows the open tasks, recent decisions and waiting handoffs. |
| **No re-deciding** | `search_context` finds what was already decided, and why. |
| **No collisions** | `claim_files` reserves files before editing; a conflict says who holds them and why. |
| **Clean handoffs** | `create_handoff` leaves the state of play for whoever continues. |
| **Visibility** | A live web dashboard and a VS Code/Cursor sidebar show it all. |

## Production-ready

- **Scales out:** stateless API servers with Kubernetes autoscaling, or several servers behind Caddy on one host. Live updates flow across servers through Postgres.
- **Secure by default:** in production it refuses unsafe settings.
    - per-agent keys with rotation;
    - rate limits and brute-force lockout;
    - an audit trail;
    - secrets automatically redacted from shared notes;
    - non-root, scanned images.
- **Operable:**
    - health and readiness probes;
    - Prometheus metrics;
    - JSON logs with request IDs;
    - timeouts;
    - scheduled, verified backups with a one-command restore.

## Documentation map

| I want to… | Read |
| --- | --- |
| Try it locally | [Quickstart](docs/getting-started/quickstart.md) |
| Connect Claude Code, Cursor, VS Code or Codex | [Connect your AI tool](docs/getting-started/connect.md) |
| Understand the ideas | [Core concepts](docs/getting-started/concepts.md) |
| Stop agents editing the same files | [File claims](docs/guides/file-claims.md) |
| Manage keys and roles | [Users, roles and keys](docs/guides/access.md) |
| Deploy for my team | [Choosing a setup](docs/deploy/index.md): [Docker Compose](docs/deploy/compose.md) or [Kubernetes](docs/deploy/kubernetes.md) |
| Run it day to day | [Monitoring](docs/operate/monitoring.md) · [Backups](docs/operate/backups.md) · [Scaling](docs/operate/scaling.md) · [Troubleshooting](docs/operate/troubleshooting.md) |
| Look up an endpoint, tool or setting | [API explorer](docs/reference/api.md) · [MCP tools](docs/reference/mcp-tools.md) · [Configuration](docs/reference/configuration.md) · [Events](docs/reference/events.md) |
| Understand the security model | [Security](docs/security.md) |
| Contribute | [Architecture](docs/development/architecture.md) · [Testing](docs/development/testing.md) |

## Develop

```bash
uv sync                                   # Python deps (needs uv: https://astral.sh/uv)
uv run pytest                             # tests (SQLite; see docs for Postgres)
uv run --group docs mkdocs serve          # docs site with live reload at http://127.0.0.1:8000
cd web && npm ci && npm run dev           # dashboard at http://localhost:5173
```

See [CHANGELOG.md](CHANGELOG.md) for what's new. MIT licensed.
