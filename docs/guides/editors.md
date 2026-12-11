# Editor plugins and auto-presence

AI tools talk to Erid over MCP. These plugins bring the same shared state to the **humans** on the team, inside their editor.

## VS Code and Cursor extension

`editors/vscode/` is one extension that installs into VS Code, Cursor and other VS Code forks.

- **Live sidebar:** Tasks, Decisions and Presence views that update in real time.
- **Quick actions:** create, complete and delete tasks; record decisions (pre-filled with the current file); search. All from the command palette.
- **Auto-presence:** tells everyone "you're editing `<file>`", so agents see you too.
- **MCP setup:** the **AI Context Hub: Set Up MCP Config** command writes `.vscode/mcp.json` (or Cursor's `.cursor/mcp.json`), so the editor's AI agent shares the same workspace.

Build and install it:

```bash
cd editors/vscode && npm install && npm run compile && npx vsce package
# then in the editor: "Extensions: Install from VSIX…" → ai-context-hub-<version>.vsix
```

Connect with **AI Context Hub: Connect**. Your key is stored in the editor's secure storage, never in `settings.json`.

| Setting | Default |
| --- | --- |
| `contextHub.apiBase` | `http://localhost:8000` |
| `contextHub.workspaceSlug` | — |
| `contextHub.actorName` | your git name |
| `contextHub.autoPresence` | `true` |
| `contextHub.heartbeatSeconds` | `240` |
| `contextHub.repoPath` | the workspace folder |

## Claude Code plugin

A terminal has no sidebar, so `editors/claude-code/` adds **slash commands** instead: `/hub:summary`, `/hub:tasks`, `/hub:task-create`, `/hub:decision-record`, `/hub:search`, `/hub:catch-up` and more. It bundles the stdio MCP server.

```bash
# from a Claude Code session started at the repo root
/plugin marketplace add .
/plugin install context-hub@erid
```

It reads `API_BASE`, `WORKSPACE_SLUG` and `WORKSPACE_API_KEY` from your shell. Use either this plugin or the [global HTTP server](../getting-started/connect.md), not both.

## Auto-presence without an editor plugin

`mcp-server/src/watcher.py` watches a folder and reports the most recently edited file as your presence. It's handy for agents or editors without a plugin:

```bash
API_BASE=http://localhost:8000 WORKSPACE_SLUG=my-project WORKSPACE_API_KEY=$ERID_API_KEY \
  uv run python mcp-server/src/watcher.py
```

| Variable | Default |
| --- | --- |
| `WATCH_ROOT` | current folder |
| `WATCH_INTERVAL` | `15` seconds |
| `PRESENCE_NAME` | your git `user.name`, else `$USER` |

## Codex CLI

Codex has no plugin UI; its integration is the MCP config alone. See [Connect your AI tool](../getting-started/connect.md).
