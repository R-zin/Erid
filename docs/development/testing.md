# Testing

## Run the tests

=== "Quick (SQLite, no services)"

    ```bash
    uv run pytest
    ```

=== "Full (Postgres)"

    Adds the Postgres-only tests: migrations, live events across processes, concurrency.

    ```bash
    ERID_TEST_DATABASE_URL=postgresql+asyncpg://postgres:postgres@localhost:5432/erid_test \
      EVENT_BUS_BACKEND=memory uv run pytest
    ```

=== "Dashboard"

    ```bash
    cd web && npm ci && npm test && npm run build
    ```

=== "Lint"

    ```bash
    uv run ruff format --check api mcp-server tests scripts
    uv run ruff check api mcp-server tests scripts
    ```

=== "Docs site"

    ```bash
    uv run --group docs mkdocs serve      # live preview at http://127.0.0.1:8000
    uv run --group docs mkdocs build --strict
    ```

## What the suites prove

| Suite | Proves |
| --- | --- |
| `test_api_fuzz.py` | Every REST operation gets ~30 hostile variants (huge, empty, NUL, emoji and injection strings, absurd numbers, wrong types, bad IDs, garbage bodies). Any 5xx fails. |
| `test_mcp_fuzz.py` | Every MCP tool gets hostile arguments; errors never leak internals. |
| `test_properties.py` | Hypothesis properties for path rules, claim overlap, redaction, log redaction and rate-limit parsing. |
| `test_hardening_bugs.py` | Regressions for every bug found, tenant isolation, and every workspace route refusing anonymous callers. |
| `test_multi_instance.py` | Three real API processes on a fresh database. Covers concurrent migrations, cross-server live events, tokens on every server, shared rate limits and lockout, a claim race with one winner, recovery after the live-event connections are killed, and graceful shutdown. |
| `test_migrations.py` | Migrations match the models, downgrade and re-apply, and don't mute the app's logging. |
| `test_timeouts.py`, `test_request_logging.py`, `test_key_rotation.py` | Timeouts, request IDs and logs, key rotation. |
| `test_security_hardening.py`, `test_secret_scanning.py`, `test_claims.py`, `test_scaling.py` | Security controls and features. |
| `test_deploy_manifests.py`, `test_dependency_lock.py` | Kubernetes/Compose consistency; the image installs exactly what's audited. |
| `test_contract.py` | `api/openapi.json` is current, and the clients only call real routes. |
| `test_docs.py` | Every setting the app reads and every MCP tool is documented on this site. |
| `mcp-server/tests/` | The stdio MCP server end to end against a live API. |

## What CI runs

Every pull request runs:

- lint;
- both test suites;
- the dashboard, VS Code and JetBrains builds;
- dependency audits and image scans (Trivy);
- Kubernetes manifest validation (kubeconform);
- a load smoke test;
- the full Docker Compose stack;
- the **production** Compose stack: 3 API servers behind Caddy in production mode, with a backup/restore round trip and scaling 3 → 1 → 4;
- a strict build of this documentation site.

## Bugs the testing found

All fixed, all with regression tests:

1. Over-long field values reached Postgres and returned **500**.
2. Tokens survived key rotation and carried over to a new workspace reusing a name.
3. Several servers starting together **crashed** while migrating (4 of 6).
4. A huge pagination offset overflowed the database (500).
5. A lone UTF-16 surrogate in JSON broke the error response (500).
6. NUL characters reached Postgres (500).
7. MCP errors exposed raw database messages.
8. Live events could silently stay on one server.
9. The task list had no limit.
10. Startup migrations **silently disabled the app's logging** for the life of the process.
11. 24 known vulnerabilities in dependencies, and 5 in pip's bundled packages in the API image.

## Load testing

```bash
uv run python scripts/loadtest.py --urls http://localhost:8000 --workspaces 5 --agents-per-workspace 4 --duration 30
```

Results and capacity guidance are in [Scaling and performance](../operate/scaling.md#how-much-capacity-do-i-need).
