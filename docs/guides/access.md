# Users, roles and keys

Every request to a secured workspace carries a **credential**. This page covers how to create credentials, give each agent its own, and revoke or rotate them.

## The three kinds of credential

| Credential | Who it's for | How to send it |
| --- | --- | --- |
| **Owner key** | The workspace's admin. Returned once, when the workspace is created. | `X-API-Key: <key>` |
| **Actor key** | One person, agent or bot, with its own role. Returned once, when the actor is created. | `X-API-Key: <key>` |
| **Token** | Short-lived (12 h) credential exchanged from either key, or issued by Google/GitHub login. | `Authorization: Bearer <token>` |

Erid stores only a hash of each key, so a lost key can't be recovered, only replaced.

## Give each agent its own key

```bash
curl -s -X POST https://erid.example.com/api/workspaces/my-project/actors \
  -H "X-API-Key: $OWNER_KEY" -H 'content-type: application/json' \
  -d '{"name": "claude-backend", "role": "writer"}'
# → {"id": "…", "name": "claude-backend", "role": "writer", "api_key": "…"}   (key shown once)
```

| Role | Can |
| --- | --- |
| `reader` | Read everything. |
| `writer` | Read, write tasks, decisions and handoffs, send presence and claim files. |
| `owner` | Everything, including creating and revoking actors and keys. |

For finer control, pass `permissions` instead of relying on the role's defaults. The options are `read`, `write_tasks`, `write_decisions`, `write_handoffs`, `presence`, `admin_keys` and `owner`.

```json
{"name": "ci-bot", "role": "reader", "permissions": ["read", "write_tasks"]}
```

!!! success "Why bother?"
    Writes are attributed to the actor, so you can see which agent made which decision. A compromised agent can also be cut off without touching anyone else.

## Exchange a key for a token

Tokens expire in 12 hours, which limits the damage if one leaks into a log or a screenshot:

```bash
curl -s -X POST https://erid.example.com/api/workspaces/my-project/token \
  -H 'content-type: application/json' -d "{\"api_key\": \"$ACTOR_KEY\"}"
# → {"access_token": "eyJ…", "token_type": "bearer", "expires_in": 43200}
```

## Rotate or revoke

| Situation | Do this | Effect |
| --- | --- | --- |
| An agent's key may have leaked | The agent calls `POST /actors/me/rotate-key`, or an admin calls `POST /actors/{id}/rotate-key` | New key returned once; the old key **and every token made from it** stop working immediately |
| The owner key may have leaked | `POST /workspaces/{slug}/rotate-key` | Same, for the owner key |
| Someone leaves the team | `DELETE /actors/{id}` | Their keys and tokens stop working |

Every one of these is recorded in the [audit trail](../security.md#audit-trail).

## Log in with Google or GitHub

People can sign in to the dashboard with Google or GitHub instead of pasting keys. An admin creates the actor first, then sends an invite:

```bash
curl -s -X POST https://erid.example.com/api/workspaces/my-project/actors/$ACTOR_ID/oauth-invite \
  -H "X-API-Key: $OWNER_KEY" -H 'content-type: application/json' \
  -d '{"email": "alice@example.com"}'
# → {"login_urls": {"github": "https://…/api/auth/github/login?slug=my-project&invite=…", "google": "…"}}
```

Send the person a `login_urls` entry. Invites:

- are single-use;
- expire after 7 days;
- work only in their own workspace;
- when `email` is given, work only for an account whose **verified** email matches.

To enable social login, register an OAuth app with the provider, then set `ERID_SESSION_SECRET` and the `ERID_OAUTH_*` settings ([configuration](../reference/configuration.md#oauth-social-login)). Callback URLs:

- Google: `{ERID_OAUTH_REDIRECT_BASE}/api/auth/google/callback`
- GitHub: `{ERID_OAUTH_REDIRECT_BASE}/api/auth/github/callback`

## Open workspaces (local development only)

By default Erid creates a workspace the first time any slug is used, with **no key at all**. That's convenient on your laptop and dangerous anywhere else. Production mode turns it off; to turn it off yourself, set `ERID_ALLOW_OPEN_WORKSPACES=0`. Then:

- unknown slugs return **404** instead of being created;
- keyless workspaces grant nothing;
- workspaces are created only with `POST /api/workspaces`, which requires `X-Admin-Token` when `ERID_ADMIN_TOKEN` is set.

Have keyless workspaces already? Claim their keys with `POST /workspaces/{slug}/secure` *before* turning open workspaces off.
