# Launch checklist

Use this before inviting your first users to a hosted Erid. It assumes the [Docker Compose setup](compose.md); the same items apply to [Kubernetes](kubernetes.md).

A **soft launch** means a small, invite-only group on one instance. Nothing is announced publicly yet. The goals are to find rough edges and confirm that shared context really carries over between Claude Code, Cursor and Codex.

## 1. Go / no-go

### Before you start

- [ ] A server with Docker and Compose, ports **80** and **443** open.
- [ ] A domain whose DNS A/AAAA record points at the server.

### Configure

- [ ] `cp .env.example .env` and set:
    - `ERID_ENV=prod` and `ERID_DOMAIN=erid.example.com`
    - `POSTGRES_PASSWORD`, `ERID_ADMIN_TOKEN` and `ERID_SESSION_SECRET`: generate each with `openssl rand -hex 32`
    - a JWT keypair (`ERID_JWT_PRIVATE_KEY` / `ERID_JWT_PUBLIC_KEY`); `.env.example` shows the two `openssl` commands
    - optional: Google/GitHub login, with callback `https://$ERID_DOMAIN/api/auth/<provider>/callback`

### Deploy and verify

- [ ] `./infra/deploy.sh`. If a setting is unsafe, the API refuses to start and its log says exactly what to fix.
- [ ] `https://$ERID_DOMAIN/health` returns `{"status":"ok"}`.
- [ ] Smoke test from your laptop:
    1. Create a test workspace ([below](#2-onboarding-a-tester)).
    2. Connect Claude Code ([how](../getting-started/connect.md)).
    3. Ask it for a workspace summary, then to record a decision.
    4. Watch the decision appear on the dashboard.
- [ ] Backups: confirm a dump appears (`./infra/restore.sh` lists them), and do **one test restore** before launch ([how](../operate/backups.md)).
- [ ] Copy backups off the server (for example a nightly `rsync` or `restic`).
- [ ] An uptime check on `https://$ERID_DOMAIN/health`; any free pinger is fine.

### Known gaps (acceptable for a soft launch)

- The dashboard's "create workspace" button doesn't work once `ERID_ADMIN_TOKEN` is set. The operator creates workspaces with the command below.
- There's no error-reporting service (such as Sentry) yet. Watch the logs and [metrics](../operate/monitoring.md).

## 2. Onboarding a tester

```bash
# Operator: create the team's workspace and capture the owner key (shown once).
curl -s -XPOST "https://$ERID_DOMAIN/api/workspaces?slug=acme" \
  -H "X-Admin-Token: $ERID_ADMIN_TOKEN" | jq -r .api_key
```

Send the owner key over a private channel (a password manager share, not email), along
with the message below.

## 3. Launch materials

### Invite message (DM / email to each tester)

> Hey! I'm soft-launching **Erid**, a shared, real-time memory for AI coding tools.
> Claude Code, Cursor and Codex all read and write the same project state: open tasks,
> decisions, handoffs and who's editing what. A new session starts with the full picture
> instead of from zero.
>
> You're one of a handful of early users. Setup takes about 2 minutes:
>
> ```bash
> claude mcp add --transport http erid https://ERID_DOMAIN/mcp \
>   --header "X-Erid-Workspace: YOUR_SLUG" \
>   --header "X-API-Key: YOUR_KEY"
> ```
>
> (Cursor and Codex configs: https://github.com/R-zin/Erid/tree/main/clients)
> Dashboard: https://ERID_DOMAIN. Paste your key to see everything live.
>
> Try it for a week on a real project. At the end of a session, ask your agent to
> "leave a handoff". At the start of the next one, ask it to "catch up". Then tell me
> what broke, what was confusing, and whether it saved you any re-explaining.
> It's early: expect rough edges, and please don't put secrets in decisions or tasks yet.

### Short post (for a small community / friends' Discord, once testers are happy)

> Built **Erid**: a self-hostable, real-time context server for AI coding agents.
> Every MCP-capable tool (Claude Code, Cursor, Codex CLI) shares one live project state:
> tasks, decisions, handoffs and presence, with a dashboard streaming over WebSocket.
> No more agents re-deciding things another session already settled.
> FastAPI + Postgres, MIT licensed: https://github.com/R-zin/Erid. Looking for a few
> teams to try the hosted beta; DM me.

## 4. Feedback loop

- One feedback channel (a GitHub Discussion or a small group chat) and a weekly 15-minute
  check-in per tester.
- Ask the same three questions every time: *What did your agent pick up from Erid that it
  would otherwise have asked you? What went wrong? What would make you stop using it?*
- Triage into GitHub issues labelled `softlaunch`. Fix blockers within the week.

## 5. Exit criteria for a public launch

- ≥ 3 teams have used it for ≥ 2 weeks with no data loss and no security incident.
- Rate limiting and error reporting are in place, and backups are verified by a restore.
- The self-serve signup path is decided: OAuth sign-up with automatic workspace creation,
  or a waitlist.
