"""Request and database timeouts."""

import asyncio

import pytest
from app.core.settings import settings
from app.db.session import _engine_options
from app.services import context as svc
from conftest import IS_POSTGRES, TEST_DATABASE_URL
from httpx import AsyncClient
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError
from sqlalchemy.ext.asyncio import create_async_engine

pytestmark = pytest.mark.asyncio


@pytest.fixture(autouse=True)
def _restore():
    saved = settings.request_timeout_seconds
    yield
    object.__setattr__(settings, "request_timeout_seconds", saved)


async def test_slow_request_gets_504(client: AsyncClient, authed, monkeypatch):
    slug, headers = authed

    async def slow(*_a, **_k):
        await asyncio.sleep(2)

    monkeypatch.setattr(svc, "summary", slow)
    object.__setattr__(settings, "request_timeout_seconds", 0.2)
    r = await client.get(f"/api/workspaces/{slug}/summary", headers=headers)
    assert r.status_code == 504 and r.json() == {"detail": "request timed out"}
    # Other requests are unaffected.
    assert (await client.get(f"/api/workspaces/{slug}/tasks", headers=headers)).status_code == 200


async def test_database_timeout_maps_to_504_without_internals(client: AsyncClient, authed, monkeypatch):
    slug, headers = authed

    async def cancelled(*_a, **_k):
        raise DBAPIError("SELECT secret_column FROM x", {}, Exception("canceling statement due to statement timeout"))

    monkeypatch.setattr(svc, "summary", cancelled)
    r = await client.get(f"/api/workspaces/{slug}/summary", headers=headers)
    assert r.status_code == 504 and "secret_column" not in r.text


async def test_other_database_errors_are_opaque_500s(client: AsyncClient, authed, monkeypatch):
    slug, headers = authed

    async def broken(*_a, **_k):
        raise DBAPIError("SELECT secret_column FROM x", {}, Exception("relation does not exist"))

    monkeypatch.setattr(svc, "summary", broken)
    r = await client.get(f"/api/workspaces/{slug}/summary", headers=headers)
    assert r.status_code == 500 and r.json() == {"detail": "internal server error"}


def test_connections_carry_server_side_guards():
    opts = _engine_options("postgresql+asyncpg://u:p@h/db")
    guards = opts["connect_args"]["server_settings"]
    assert guards == {
        "statement_timeout": str(settings.db_statement_timeout_ms),
        "lock_timeout": str(settings.db_lock_timeout_ms),
        "idle_in_transaction_session_timeout": str(settings.db_idle_in_transaction_timeout_ms),
    }
    assert "connect_args" not in _engine_options("sqlite+aiosqlite://")


@pytest.mark.skipif(not IS_POSTGRES, reason="needs Postgres")
async def test_postgres_enforces_the_statement_timeout():
    object.__setattr__(settings, "db_statement_timeout_ms", 300)
    try:
        engine = create_async_engine(TEST_DATABASE_URL, **_engine_options(TEST_DATABASE_URL))
    finally:
        object.__setattr__(settings, "db_statement_timeout_ms", 10000)
    try:
        async with engine.connect() as conn:
            assert (await conn.execute(text("SHOW statement_timeout"))).scalar() == "300ms"
            assert (await conn.execute(text("SHOW idle_in_transaction_session_timeout"))).scalar() != "0"
            with pytest.raises(DBAPIError, match="statement timeout"):
                await conn.execute(text("SELECT pg_sleep(2)"))
    finally:
        await engine.dispose()
