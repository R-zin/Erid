# Connect your AI tool

Erid speaks **MCP over HTTP** at `/mcp`. Every MCP-capable tool connects the same way: a **URL**, a **workspace** and a **key**. Nothing needs installing on the machine.

| Setting | Value |
| --- | --- |
| URL | `http://localhost:8000/mcp` locally, or `https://your-domain/mcp` |
| Workspace | Header `X-Erid-Workspace: <slug>` (or `?workspace=<slug>` on the URL) |
| Key | Header `X-API-Key: <key>`, or `Authorization: Bearer <token>` |

!!! tip "Which key should an agent use?"
    Give each agent its own **actor key** ([how](../guides/access.md#give-each-agent-its-own-key)). Its writes are then attributed to it, its permissions can be limited, and it can be revoked on its own. Avoid handing agents the workspace's owner key.

## Set up your tool

=== "Claude Code"

    ```bash
    claude mcp add --transport http erid https://erid.example.com/mcp \
      --header "X-Erid-Workspace: my-project" \
      --header "X-API-Key: $ERID_API_KEY"
    ```

    Prefer slash commands? The repo ships a Claude Code plugin with `/hub:summary`, `/hub:catch-up` and more. See [Editor plugins](../guides/editors.md#claude-code-plugin).

=== "Cursor"

    `.cursor/mcp.json` (this project) or `~/.cursor/mcp.json` (all projects):

    ```json
    {
      "mcpServers": {
        "erid": {
          "url": "https://erid.example.com/mcp",
          "headers": { "X-Erid-Workspace": "my-project", "X-API-Key": "PASTE-YOUR-KEY" }
        }
      }
    }
    ```

=== "VS Code"

    `.vscode/mcp.json`. Note the top-level key is **`servers`**, not `mcpServers`:

    ```json
    {
      "inputs": [{ "id": "erid-key", "type": "promptString", "description": "Erid API key", "password": true }],
      "servers": {
        "erid": {
          "type": "http",
          "url": "https://erid.example.com/mcp",
          "headers": { "X-Erid-Workspace": "my-project", "X-API-Key": "${input:erid-key}" }
        }
      }
    }
    ```

    The [Erid VS Code extension](../guides/editors.md#vs-code-and-cursor-extension) can write this file for you.

=== "Codex CLI"

    `~/.codex/config.toml`:

    ```toml
    [mcp_servers.erid]
    url = "https://erid.example.com/mcp"
    http_headers = { "X-Erid-Workspace" = "my-project" }
    env_http_headers = { "X-API-Key" = "ERID_API_KEY" }   # read from the environment
    ```

=== "Any stdio-only client"

    Some clients can only launch a local process. Run the bundled stdio server from a checkout of this repo. It has the identical tool set and talks to the API over REST:

    ```bash
    API_BASE=https://erid.example.com \
    WORKSPACE_SLUG=my-project \
    WORKSPACE_API_KEY=$ERID_API_KEY \
      uv run python mcp-server/src/server.py --transport stdio
    ```

Ready-made config files for each tool are in [`clients/`](https://github.com/R-zin/Erid/tree/main/clients).

## Check it works

Ask the tool: *"Use Erid to summarize the workspace."* It should call `workspace_summary` and report task and decision counts.

??? failure "It says the workspace is not found (404)"
    The slug in `X-Erid-Workspace` doesn't exist. On a production server, workspaces must be created by the operator first ([how](../deploy/launch-checklist.md#2-onboarding-a-tester)).

??? failure "It says invalid credentials (403) or too many requests (429)"
    Check the key belongs to **this** workspace. After several wrong keys, your address is locked out for up to a minute (brute-force protection), so wait and try again with the right one.

??? failure "The browser-based client is refused with 'origin not allowed'"
    Browser pages may only call `/mcp` from origins in `CORS_ORIGINS`. Add your app's origin to that setting.

## What your agent can now do

Once connected, the agent has [21 tools](../reference/mcp-tools.md), 6 read-only resources and 3 prompts. The most useful are:

| When | Tool |
| --- | --- |
| Starting a session | `workspace_summary`, or the `catch_up` prompt |
| Before deciding something | `search_context`, `recent_decisions` |
| After deciding something | `create_decision` |
| Before editing files | `claim_files` (then `release_files`) |
| Ending a session | `create_handoff` |
