# Handing off between sessions

AI sessions end: context fills up, a laptop closes, or work moves to another tool. A **handoff** is the note a session leaves so the next one, human or AI, can continue safely without re-deriving everything.

## The lifecycle

```mermaid
stateDiagram-v2
    [*] --> open: create_handoff
    open --> acknowledged: acknowledge_handoff<br/>(someone picked it up)
    open --> resolved: resolve_handoff
    acknowledged --> resolved: resolve_handoff<br/>(follow-up done)
    resolved --> [*]
```

## What to put in one

| Field | Example |
| --- | --- |
| `summary` *(required)* | "Migrated search to Postgres FTS; old ES client still referenced in `jobs/`." |
| `files_changed` | `api/search.py, migrations/0012_fts.py` |
| `commands_run` | `pytest tests/search -q → 41 passed` |
| `blockers` | "Needs a decision on stemming for German content." |
| `next_action` | "Remove `jobs/es_sync.py` and its cron entry." |
| `branch`, `worktree`, `task_id`, `recipient` | Optional links that help the next session find its way |

!!! tip "Secrets are scrubbed"
    Handoffs often include commands like `export GITHUB_TOKEN=…`. Erid detects common credential formats and replaces them with `[REDACTED:…]` before anyone sees them. See [Security](../security.md#secret-scanning).

## Make it automatic

Add this to your agent's project instructions (`CLAUDE.md`, `.cursorrules`, `AGENTS.md`):

```markdown
When you start, run Erid's `catch_up` prompt (or call `workspace_summary` and
`recent_handoffs` with status "open"). If you pick up a handoff, call
`acknowledge_handoff`; when its follow-up is done, call `resolve_handoff`.
Before you stop, call `create_handoff` with what you did, files changed,
commands run (and results), blockers, and the next action.
```

## Over REST

```bash
curl -s -X POST https://erid.example.com/api/workspaces/my-project/handoffs \
  -H "X-API-Key: $ERID_API_KEY" -H 'content-type: application/json' \
  -d '{"summary": "Search migrated to FTS", "next_action": "Remove jobs/es_sync.py"}'
```

List open ones with `GET /handoffs?status=open`, and move them along with `POST /handoffs/{id}/acknowledge` and `POST /handoffs/{id}/resolve`.
