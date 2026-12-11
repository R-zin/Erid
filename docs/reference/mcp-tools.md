# MCP tools

What an AI tool can do once it's [connected](../getting-started/connect.md). Every tool takes an optional `slug` to target a workspace other than the default one set by `X-Erid-Workspace`, and checks the same permission as the matching REST endpoint. Parameters marked `?` are optional.

You rarely call these by name: ask your agent in plain words ("record this decision in Erid") and it picks the tool.

## Getting oriented

| Tool | Parameters | Does |
| --- | --- | --- |
| `workspace_summary` | `slug?` | Counts of tasks, decisions, open handoffs and active claims, plus who's active. The best first call of a session. |
| `search_context` | `q`, `slug?` | Full-text search across decisions and tasks. Call it before deciding something. |
| `list_workspaces` | — | Lists every workspace you can see. |

## Tasks

| Tool | Parameters | Does |
| --- | --- | --- |
| `current_tasks` | `status?`, `slug?` | Lists tasks, optionally only `todo`, `in_progress`, `done` or `blocked`. |
| `create_task` | `title`, `assigned_to?`, `created_by?`, `slug?` | Adds a task. |
| `update_task` | `task_id`, `status?`, `title?`, `assigned_to?`, `slug?` | Changes status, title or assignee. |
| `delete_task` | `task_id`, `slug?` | Removes a task (linked decisions and handoffs are kept). |

## Decisions

| Tool | Parameters | Does |
| --- | --- | --- |
| `create_decision` | `title`, `reason?`, `related_files?`, `made_by?`, `task_id?`, `slug?` | Records a decision and why. Link it to a task with `task_id`. |
| `recent_decisions` | `limit?`, `slug?` | The latest decisions (default 20). |
| `task_decisions` | `task_id`, `slug?` | Decisions linked to one task. |
| `delete_decision` | `decision_id`, `slug?` | Removes a decision. |

## Handoffs

| Tool | Parameters | Does |
| --- | --- | --- |
| `create_handoff` | `summary`, `task_id?`, `recipient?`, `branch?`, `worktree?`, `files_changed?`, `commands_run?`, `blockers?`, `next_action?`, `created_by?`, `slug?` | Leaves the state of play for the next session. See [Handoffs](../guides/handoffs.md). |
| `recent_handoffs` | `status?`, `limit?`, `slug?` | Lists handoffs; pass `status="open"` for ones waiting to be picked up. |
| `acknowledge_handoff` | `handoff_id`, `slug?` | "I'm picking this up" (open → acknowledged). |
| `resolve_handoff` | `handoff_id`, `slug?` | "The follow-up is done" (→ resolved). |

## Presence and file claims

| Tool | Parameters | Does |
| --- | --- | --- |
| `update_presence` | `actor_name`, `current_file?`, `current_task?`, `actor_type?`, `slug?` | Tells everyone what you're working on. |
| `active_developers` | `slug?` | Who has been active in the last 10 minutes. |
| `claim_files` | `paths`, `ttl_seconds?`, `exclusive?`, `reason?`, `task_id?`, `holder?`, `slug?` | Reserves files before editing; returns `granted` and `conflicts`. See [File claims](../guides/file-claims.md). |
| `release_files` | `paths?`, `holder?`, `slug?` | Releases your claims (all if `paths` is omitted). |
| `list_claims` | `path?`, `slug?` | Shows active claims. |
| `check_files` | `paths`, `holder?`, `slug?` | Says who claims these paths, without claiming. |

!!! info "Attribution"
    `created_by`, `made_by` and `holder` are ignored when you connect with an actor key: your work is always recorded under your own actor name.

## Resources (read-only)

Clients that support MCP resources can pull these straight into context:

| URI | Contents |
| --- | --- |
| `workspace://index` | All workspaces |
| `workspace://{slug}/summary` | The workspace summary |
| `workspace://{slug}/tasks` | Tasks |
| `workspace://{slug}/decisions` | Recent decisions |
| `workspace://{slug}/handoffs` | Handoffs |
| `workspace://{slug}/presence` | Who's active |

## Prompts

| Prompt | Use it to |
| --- | --- |
| `catch_up` | Brief an agent that just joined: open handoffs first, then tasks, decisions and who's active. |
| `summarize_workspace` | Get a summary of the workspace's current state. |
| `standup_report` | Draft a standup-style report of recent work. |

## Errors

A failed tool call comes back as a tool error with a plain message: `workspace 'x': invalid credentials`, a missing permission, or `internal error … it has been logged`. Database details are never included.
