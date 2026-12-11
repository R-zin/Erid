---
hide:
  - navigation
---

# Erid

**A shared, real-time memory for your AI coding agents.**

Claude Code, Cursor and Codex each start every session from zero, and none of them knows what the others just did. Erid gives them one shared place for the state of a project:

- the **tasks** in flight;
- the **decisions** already made;
- **handoffs** between sessions;
- **who is editing what**.

Every agent, and every human on the team, reads and writes that same state, live.

```mermaid
flowchart LR
    CC[Claude Code] -- MCP --> E
    CU[Cursor] -- MCP --> E
    CX[Codex CLI] -- MCP --> E
    VS[VS Code extension] --> E
    D[Web dashboard] -- live updates --> E
    E[(Erid<br/>tasks · decisions · handoffs<br/>presence · file claims)]
```

<div class="grid cards" markdown>

-   :material-rocket-launch:{ .lg .middle } **Try it in 5 minutes**

    ---

    Start Erid with Docker, create a workspace and connect your first AI tool.

    [:octicons-arrow-right-24: Quickstart](getting-started/quickstart.md)

-   :material-power-plug:{ .lg .middle } **Connect your AI tool**

    ---

    Copy-paste setup for Claude Code, Cursor, VS Code and Codex.

    [:octicons-arrow-right-24: Connect](getting-started/connect.md)

-   :material-lightbulb-on:{ .lg .middle } **Understand the ideas**

    ---

    Workspaces, tasks, decisions, handoffs, presence and file claims, in plain words.

    [:octicons-arrow-right-24: Core concepts](getting-started/concepts.md)

-   :material-api:{ .lg .middle } **Explore the API**

    ---

    Every endpoint, documented, with "Try it out" against your own server.

    [:octicons-arrow-right-24: API explorer](reference/api.md)

-   :material-server:{ .lg .middle } **Run it for your team**

    ---

    Single-server Docker Compose with HTTPS and backups, or Kubernetes with autoscaling.

    [:octicons-arrow-right-24: Deploy](deploy/index.md)

-   :material-shield-lock:{ .lg .middle } **Security built in**

    ---

    Per-agent keys, rate limits, an audit trail, and secrets automatically redacted from shared notes.

    [:octicons-arrow-right-24: Security](security.md)

</div>

## Why teams use it

| Without Erid | With Erid |
| --- | --- |
| Every new agent session re-discovers the project from scratch. | A session calls `workspace_summary` (or the `catch_up` prompt) and knows the open tasks, recent decisions and waiting handoffs. |
| Two agents re-decide the same question differently. | `search_context` surfaces what was already decided, and why. |
| Two agents edit the same file and overwrite each other. | `claim_files` reserves files first; a conflicting claim comes back with who holds it and why. |
| Work stops when a session ends. | `create_handoff` leaves the state of play for whoever picks up next. |
| Nobody can see what the agents are doing. | The dashboard and the editor sidebar show it all, live. |

## How it fits together

Erid is one API server backed by Postgres. AI tools connect over **MCP** (the Model Context Protocol) at `/mcp`, so there's nothing to install on each machine: you give each tool a URL and a key. Humans use the **web dashboard** or the **VS Code / Cursor extension**. Everything is also available as a plain **REST API** with a live **WebSocket** stream.

!!! tip "New here?"
    Follow the [Quickstart](getting-started/quickstart.md). It takes about five minutes and ends with your AI tool writing its first decision into Erid.
