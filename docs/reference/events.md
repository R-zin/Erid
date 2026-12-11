# Real-time events

Every change in a workspace is published live. The dashboard and the editor extension use this to update instantly, and you can too.

## Connect

```text
wss://erid.example.com/api/workspaces/{slug}/ws?api_key=<key>
```

Browsers can't set headers on WebSockets, so the key (or `?token=<jwt>`) goes in the URL. Erid never writes query strings to its logs. Other clients may send `X-API-Key` instead.

Try it from a terminal (with [websocat](https://github.com/vi/websocat)):

```bash
websocat "ws://localhost:8000/api/workspaces/my-project/ws?api_key=$ERID_API_KEY"
```

## Message shape

```json
{
  "workspace": "my-project",
  "type": "decision_created",
  "data": { "id": "…", "title": "Use Postgres FTS", "reason": "…", "made_by": "claude-backend", "…": "…" },
  "ts": "2026-12-11T10:15:02.114000+00:00",
  "seq": 4182
}
```

`data` is the same object the REST API returns for that item. `seq` is the event's position in the workspace history; remember the last one you saw.

## Event types

| Type | When | `data` |
| --- | --- | --- |
| `task_created` / `task_updated` | A task is added or changed | The task |
| `task_deleted` | A task is removed | `{id, workspace_id}` |
| `decision_created` | A decision is recorded | The decision |
| `decision_deleted` | A decision is removed | `{id, workspace_id}` |
| `handoff_created` / `handoff_updated` | A handoff is left, picked up or resolved | The handoff |
| `handoff_deleted` | A handoff is removed | `{id, workspace_id}` |
| `files_claimed` | Files are claimed or a claim renewed | `{holder, claims: [...]}` |
| `files_released` | Claims are released | `{claim_ids: [...]}` |
| `presence_updated` | Someone sends a heartbeat | The presence entry (live only, no `seq`) |
| `workspace_deleted` | The workspace is deleted | `{slug}` (live only) |

The server also sends two control messages:

| Message | Meaning |
| --- | --- |
| `{"type": "ping"}` | A keep-alive after 30 s of quiet. Ignore it. |
| `{"type": "resync_required"}` | The server can't replay what you missed (see below). Reload over REST. |

## Never miss an event

Reconnect with the last `seq` you received:

```text
/api/workspaces/my-project/ws?api_key=…&since=4182
```

The server replays everything after `4182`, then continues live. If you were away too long (history is kept 72 hours, `ERID_EVENT_RETENTION_HOURS`) or more than 500 events behind, you get `resync_required` first. Fetch a fresh snapshot over REST, then carry on.

```mermaid
sequenceDiagram
    participant C as Client
    participant E as Erid
    C->>E: connect ?since=4182
    alt history available
        E-->>C: events 4183…4190 (replay)
        E-->>C: live events…
    else too far behind
        E-->>C: {"type": "resync_required"}
        C->>E: GET /tasks, /decisions, … (snapshot)
        E-->>C: live events…
    end
```

## Close codes

| Code | Meaning |
| --- | --- |
| `1008` | Bad credentials, no read permission, a disallowed Origin, or an invalid `since` |
| `1012` | The server is restarting. Reconnect (another server will answer) with `since`. |
| `1013` | The server is at its connection limit. Retry shortly. |

**Across servers:** events travel through Postgres to every API server, so you can connect to any of them and still see writes made through the others.
