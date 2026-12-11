# Quickstart

In about five minutes you'll run Erid on your machine, create a workspace, connect an AI tool, and watch it record a decision on the live dashboard.

**You need:** [Docker](https://docs.docker.com/get-docker/) with Compose, and one AI coding tool (Claude Code, Cursor, VS Code or Codex).

## 1. Start Erid

```bash
git clone https://github.com/R-zin/Erid.git
cd Erid
docker compose up -d postgres api web
```

Check that it's up:

```bash
curl http://localhost:8000/health
# {"status":"ok"}
```

??? question "Port 8000 or 8080 already in use?"
    Stop whatever is using it, or change the left-hand side of the `ports:` mapping in `docker-compose.yml` (for example `"9000:8000"`) and use that port everywhere below.

## 2. Create a workspace

A **workspace** holds one project's shared state. Creating one returns its **owner key**. It's shown only once, so keep it.

```bash
curl -s -X POST "http://localhost:8000/api/workspaces?slug=my-project"
```

```json
{"slug": "my-project", "name": "my-project", "created_at": "…", "api_key": "Xq3…"}
```

Save the key for the next steps:

```bash
export ERID_API_KEY="Xq3…"   # the api_key from above
```

!!! info "Give each agent its own key"
    The owner key can do everything. For day-to-day agents, [create an actor](../guides/access.md#give-each-agent-its-own-key) with its own key and role. Its work is then attributed to it, and its key can be revoked on its own.

## 3. Connect your AI tool

=== "Claude Code"

    ```bash
    claude mcp add --transport http erid http://localhost:8000/mcp \
      --header "X-Erid-Workspace: my-project" \
      --header "X-API-Key: $ERID_API_KEY"
    ```

=== "Cursor"

    Create `.cursor/mcp.json` in your project:

    ```json
    {
      "mcpServers": {
        "erid": {
          "url": "http://localhost:8000/mcp",
          "headers": { "X-Erid-Workspace": "my-project", "X-API-Key": "PASTE-YOUR-KEY" }
        }
      }
    }
    ```

=== "VS Code"

    Create `.vscode/mcp.json`. VS Code prompts for the key, so it never sits in the file:

    ```json
    {
      "inputs": [{ "id": "erid-key", "type": "promptString", "description": "Erid API key", "password": true }],
      "servers": {
        "erid": {
          "type": "http",
          "url": "http://localhost:8000/mcp",
          "headers": { "X-Erid-Workspace": "my-project", "X-API-Key": "${input:erid-key}" }
        }
      }
    }
    ```

=== "Codex CLI"

    Add to `~/.codex/config.toml`. The key is read from the `ERID_API_KEY` environment variable:

    ```toml
    [mcp_servers.erid]
    url = "http://localhost:8000/mcp"
    http_headers = { "X-Erid-Workspace" = "my-project" }
    env_http_headers = { "X-API-Key" = "ERID_API_KEY" }
    ```

More options, including the stdio server and the editor plugins, are in [Connect your AI tool](connect.md).

## 4. Open the dashboard

Go to **<http://localhost:8080>**, add the workspace `my-project`, and paste your key. You'll see tasks, decisions, handoffs and who's active, updating live.

## 5. Try it

Ask your AI tool, in plain words:

> Use Erid to give me a summary of the workspace.

> Record a decision in Erid: we'll use Postgres full-text search instead of Elasticsearch, because it's one less service to run.

> Claim `src/search/` in Erid while you refactor it, and release it when you're done.

> Before you finish, leave an Erid handoff describing what you did and what's next.

Watch each one appear on the dashboard as it happens. That's the whole loop: every agent you connect to `my-project` now sees the same decisions, tasks and handoffs.

## Next steps

- [Core concepts](concepts.md): what each piece is for.
- [Connect more tools](connect.md), so a second agent can see what the first one did.
- [Deploy for your team](../deploy/index.md) when you're ready to share it.
