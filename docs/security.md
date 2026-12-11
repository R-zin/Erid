# Security

Everything in an Erid workspace is shared with every collaborator and fed into AI prompts. That's the point, and it's also why security is built in rather than left to configure. This page explains what Erid protects against and what you need to set.

## The short version

!!! success "In production, Erid protects you by default"
    With `ERID_ENV=production` (the production Compose setup and Kubernetes set it), Erid **refuses to start** if any of these is unsafe:

    - open (keyless) workspaces are enabled;
    - the admin token is missing or short;
    - there's no stable token-signing keypair;
    - Google/GitHub login is enabled without a session secret;
    - CORS allows any origin;
    - rate limits are off.

    The error lists exactly what to fix.

What you need to provide: a domain with HTTPS, a strong `ERID_ADMIN_TOKEN`, a JWT keypair and a database password. The [launch checklist](deploy/launch-checklist.md) walks through it.

## Who can do what

- **Workspaces are isolated.** A key or token for one workspace never works in another, and object IDs from one workspace are invisible through another (covered by tests).
- **Least privilege.** Give each agent its own [actor key](guides/access.md) with the smallest role that works (`reader` / `writer` / `owner`).
- **Attribution can't be forged.** Writes made with an actor's credential are always recorded under that actor's name.
- **Operator-only provisioning.** With `ERID_ADMIN_TOKEN` set, only the operator can create workspaces. `ERID_PUBLIC_WORKSPACE_DIRECTORY=0` hides the list of workspace names.

## Keys and tokens

- Keys are random 256-bit values; only their SHA-256 hash is stored.
- Tokens (JWTs, signed with Ed25519) last 12 hours. Each is bound to its workspace and to the key it was exchanged from, so **rotating a key revokes its tokens immediately**, and a token never works on a new workspace that reuses a deleted one's name.
- Rotate with `POST /workspaces/{slug}/rotate-key` (owner key), `POST /actors/me/rotate-key` (your own actor key) or `POST /actors/{id}/rotate-key` (admin). See [Users, roles and keys](guides/access.md#rotate-or-revoke).

## Abuse protection

| Protection | Default | Setting |
| --- | --- | --- |
| Login, provisioning and OAuth attempts per client IP, shared across all servers | 30 / minute | `ERID_RATE_LIMIT_AUTH` |
| Wrong credentials before a client is locked out for the rest of the minute | 20 / minute | `ERID_RATE_LIMIT_AUTH_FAILURES` |
| General API calls per credential, per server | 1200 / minute | `ERID_RATE_LIMIT_API` |
| Largest request body | 1 MiB | `ERID_MAX_BODY_BYTES` |
| Longest request | 30 s | `ERID_REQUEST_TIMEOUT_SECONDS` |

Over a limit, clients get **429** with a `Retry-After` header.

## Secret scanning

People paste commands like `export GITHUB_TOKEN=ghp_…` into handoffs. Erid scans every task, decision, handoff, presence update and claim reason for well-known credential formats:

- AWS, GitHub, Anthropic, OpenAI, Slack, Stripe, Google and npm keys;
- private keys and JWTs;
- passwords inside URLs and `Authorization: Bearer` headers.

=== "redact (default)"

    The secret is replaced and the write goes through:

    ```text
    export GITHUB_TOKEN=[REDACTED:github_token] && make deploy
    ```

=== "reject"

    `ERID_SECRET_SCANNING=reject` refuses the write with **422**, naming the field and the kind of secret, so the author can remove it.

=== "off"

    `ERID_SECRET_SCANNING=off` disables scanning.

Every finding is recorded in the audit trail by field and rule, **never the secret itself**.

## Audit trail

Admins can see security-relevant events for their workspace:

```bash
curl -s "https://erid.example.com/api/workspaces/my-project/audit?limit=20" -H "X-API-Key: $OWNER_KEY"
```

It records:

- provisioning, claiming, key rotation and deletion;
- actors created and revoked;
- tokens issued and refused;
- Google/GitHub logins and invites;
- rejected credentials;
- secrets found in writes.

Each entry has the client address, the outcome and the request ID. Entries are kept for 90 days (`ERID_AUDIT_RETENTION_DAYS`) and survive workspace deletion for the operator, but are never visible to a new workspace that reuses the name.

## Network and browser protections

- **HTTPS everywhere** in the production setups (Caddy or your ingress), with HSTS.
- **Origin checks.** Browsers may only call `/mcp` and open WebSockets from origins in `CORS_ORIGINS`, which blocks DNS-rebinding and cross-site WebSocket hijacking. CLI and editor clients aren't affected.
- **Strict headers** on API responses: `nosniff`, `X-Frame-Options: DENY`, `no-referrer`, `no-store` and a deny-all CSP.
- **Input limits.** Every field has a length cap; workspace names are validated; NUL characters are refused; errors never echo your input back.

## Logs don't leak credentials

- Query strings are never logged, so `?api_key=` (which the dashboard's live connection must use) stays out of logs.
- Errors never include SQL or driver messages.
- Each request carries an `X-Request-ID` that shows up in every log line and audit entry it caused.

## Supply chain and containers

- Images run **as non-root** with a read-only filesystem and all Linux capabilities dropped. Kubernetes enforces the `restricted` Pod Security Standard and network policies.
- The API image installs exactly the hash-verified versions CI tested, and pip isn't shipped in it.
- CI runs on every change:
    - dependency audits (pip-audit, npm audit);
    - image scans with Trivy;
    - weekly Dependabot updates.

## Reporting a vulnerability

Please report suspected vulnerabilities privately, not in a public issue: use **Security → Report a vulnerability** on the GitHub repository if private reporting is enabled, or contact the maintainer directly.
