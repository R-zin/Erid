# Coordinating with file claims

When several agents work on one repository, the classic failure is two of them editing the same file at once. **File claims** let an agent say *"I'm about to edit these"* before it starts, and tell it if someone else already said so.

## How it works

```mermaid
sequenceDiagram
    participant A as Agent A
    participant E as Erid
    participant B as Agent B
    A->>E: claim_files(["src/auth/"], reason="refactor login")
    E-->>A: granted
    B->>E: claim_files(["src/auth/login.py"])
    E-->>B: conflict: held by Agent A ("refactor login") until 15:30
    Note over B: B picks other work, or coordinates
    A->>E: release_files()
    B->>E: claim_files(["src/auth/login.py"])
    E-->>B: granted
```

- **Advisory, not a lock.** Nothing stops a write. Claims make intent visible so agents can coordinate.
- **Paths, folders or patterns.** `src/auth/login.py`, `src/auth/` (everything under it) or `src/**/*.py`.
- **Exclusive or shared.** Exclusive (the default) conflicts with anyone else's overlapping claim. Shared claims coexist with other shared claims, which suits read-only work.
- **Expiry.** Each claim lasts `ttl_seconds` (1 minute to 24 hours, default 1 hour). Claiming the same path again renews it.
- **Fair under races.** If several agents claim the same file at the same moment, exactly one wins.

## From an AI tool (MCP)

Ask your agent in plain words, for example *"Claim `src/auth/` in Erid before you start, and release it when you're done."* The tools are:

| Tool | Does |
| --- | --- |
| `claim_files(paths, ttl_seconds=3600, exclusive=True, reason=None, task_id=None)` | Claims what's free; returns `granted` and `conflicts` |
| `release_files(paths=None)` | Releases your claims (all of them if `paths` is omitted) |
| `list_claims(path=None)` | Shows active claims, optionally only those overlapping a path |
| `check_files(paths)` | Says who claims these paths, without claiming anything |

A good habit for agents, which you can put in your project instructions (`CLAUDE.md`, `.cursorrules`, `AGENTS.md`):

```markdown
Before editing files, call `claim_files` for them in Erid. If a path comes back
under `conflicts`, don't edit it: pick other work or ask. Call `release_files`
when you finish.
```

## Over REST

```bash
# Claim
curl -s -X POST https://erid.example.com/api/workspaces/my-project/claims \
  -H "X-API-Key: $ERID_API_KEY" -H 'content-type: application/json' \
  -d '{"paths": ["src/auth/"], "reason": "refactor login", "ttl_seconds": 1800}'
```

```json
{
  "ok": true,
  "granted": [{"id": "…", "path": "src/auth/**", "holder": "agent-a", "exclusive": true,
               "reason": "refactor login", "expires_at": "2026-12-11T15:30:00Z"}],
  "conflicts": []
}
```

Other calls: `GET /claims`, `POST /claims/check`, `POST /claims/release`, and `DELETE /claims/{id}` (your own, or anyone's as an admin). Try them in the [API explorer](../reference/api.md).

## Warn before committing: a pre-commit hook

Save as `.git/hooks/pre-commit` and make it executable. It refuses a commit that touches files someone else has claimed:

```bash
#!/usr/bin/env bash
set -euo pipefail
files=$(git diff --cached --name-only | python3 -c 'import json,sys; print(json.dumps([l.strip() for l in sys.stdin if l.strip()]))')
[ "$files" = "[]" ] && exit 0
result=$(curl -sf -X POST "$ERID_URL/api/workspaces/$ERID_WORKSPACE/claims/check" \
  -H "X-API-Key: $ERID_API_KEY" -H 'content-type: application/json' -d "{\"paths\": $files}")
echo "$result" | python3 -c '
import json, sys
busy = [c for c in json.load(sys.stdin) if c["claimed_by_others"]]
for c in busy:
    h = c["claims"][0]
    print(f"✗ {c[\"path\"]} is claimed by {h[\"holder\"]}: {h[\"reason\"] or \"no reason given\"}")
sys.exit(1 if busy else 0)'
```

## Good to know

- Overlap detection is exact for files and folders and for a file against a pattern. Between two arbitrary patterns it's best-effort and errs on the side of reporting a conflict.
- Paths are repository-relative. Absolute paths and `..` are refused.
- The workspace summary shows the number of active claims, and claim changes stream live as `files_claimed` / `files_released` events.
