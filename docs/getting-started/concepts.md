# Core concepts

Erid has a handful of building blocks. Each one answers a question an agent (or a person) asks when it joins a project.

```mermaid
flowchart TB
    W[Workspace<br/><i>one project</i>]
    W --> T[Tasks<br/><i>what's in flight?</i>]
    W --> D[Decisions<br/><i>what's already settled?</i>]
    W --> H[Handoffs<br/><i>where did the last session stop?</i>]
    W --> P[Presence<br/><i>who's active right now?</i>]
    W --> C[File claims<br/><i>who's editing what?</i>]
    W --> A[Actors<br/><i>who is allowed to do what?</i>]
    T -. linked .- D
    T -. linked .- H
```

## Workspace

One project's shared state, identified by a **slug** such as `my-project`. Everything below belongs to exactly one workspace, and credentials for one workspace never work in another.

## Tasks

Work items with a title, a status (`todo` → `in_progress` → `done`, or `blocked`) and an optional assignee. Agents list them to see what's in flight and update them as they go.

## Decisions

A record of a choice and **why** it was made, optionally linked to a task and to the files involved. This is the memory that stops the next agent from re-deciding the same thing differently. Agents should `search_context` before deciding and `create_decision` after.

!!! example
    *"Use Postgres full-text search instead of Elasticsearch. Reason: one less service to operate; search volume is low."*

## Handoffs

What a session leaves for whoever continues the work:

- what was done;
- which files changed;
- which commands ran;
- what's blocked;
- the recommended next step.

A handoff moves through **open** → **acknowledged** (someone picked it up) → **resolved**. The `catch_up` prompt briefs a new session on open handoffs first. See [Handing off between sessions](../guides/handoffs.md).

## Presence

A heartbeat saying "I'm working on X in file Y". It shows who's active right now, human or AI. Presence older than 10 minutes counts as inactive. The editor extension and the file watcher send it automatically.

## File claims

An **advisory lease** on files, folders or patterns (`src/auth/`, `src/**/*.py`) that an agent takes before editing.

- If someone else already holds an overlapping claim, the request comes back as a **conflict** saying who holds it and why.
- Claims expire on their own (default 1 hour) unless renewed.

Claims don't block writes. They let agents see each other and coordinate. See [Coordinating with file claims](../guides/file-claims.md).

## Actors, roles and keys

An **actor** is a named identity (a person, an agent or a bot) with its own key and a role:

| Role | Can |
| --- | --- |
| `reader` | read everything |
| `writer` | read, plus write tasks, decisions and handoffs, send presence and claim files |
| `owner` | everything, including managing actors and keys |

Writes made with an actor's key are always attributed to that actor, so an agent can't sign its work with someone else's name. See [Users, roles and keys](../guides/access.md).

## Live updates

Every change is published as an **event** (`task_created`, `decision_created`, `files_claimed`, …) on the workspace's WebSocket stream. That's how the dashboard and editor sidebars update instantly, across every server. See [Real-time events](../reference/events.md).

## Glossary

MCP
:   The *Model Context Protocol*, the standard way AI tools call external tools. Erid serves it at `/mcp`.

Slug
:   A workspace's short name: letters, digits, `.`, `_` and `-`, up to 128 characters.

Owner key
:   The key returned when a workspace is created. It has full access; prefer actor keys for daily use.

Token (JWT)
:   A short-lived credential (12 hours) exchanged from a key. Rotating the key revokes it.
