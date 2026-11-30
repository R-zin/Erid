import asyncio
from collections.abc import AsyncGenerator
from pathlib import Path

from alembic import command
from alembic.config import Config
from app.core.settings import settings
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.orm import DeclarativeBase

_API_ROOT = Path(__file__).resolve().parents[2]


class Base(DeclarativeBase):
    """Declarative base for all ORM models."""


def _engine_options(url: str) -> dict:
    options: dict = {"echo": False, "pool_pre_ping": True}
    if url.startswith("postgresql"):
        options.update(
            pool_size=settings.db_pool_size,
            max_overflow=settings.db_max_overflow,
            pool_timeout=settings.db_pool_timeout,
            pool_recycle=settings.db_pool_recycle,
        )
        if settings.db_pgbouncer:
            # PgBouncer (transaction mode) hands each transaction a different
            # server connection, so server-side prepared statements can't be
            # cached across them. It also rejects unknown startup parameters,
            # so the timeouts below are set on the database role instead.
            options["connect_args"] = {"statement_cache_size": 0, "prepared_statement_cache_size": 0}
        else:
            guards = {
                "statement_timeout": settings.db_statement_timeout_ms,
                "lock_timeout": settings.db_lock_timeout_ms,
                "idle_in_transaction_session_timeout": settings.db_idle_in_transaction_timeout_ms,
            }
            options["connect_args"] = {"server_settings": {k: str(v) for k, v in guards.items() if v > 0}}
    return options


engine = create_async_engine(settings.database_url, **_engine_options(settings.database_url))

AsyncSessionLocal = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)


async def get_db() -> AsyncGenerator[AsyncSession]:
    async with AsyncSessionLocal() as session:
        yield session


async def init_db() -> None:
    """Bring the database schema up to date.

    Tests run against SQLite, which has no Alembic history, so they (and any
    explicit opt-in via ``ERID_SKIP_MIGRATIONS=1``) create the schema directly
    from the models. Real deployments run Alembic ``upgrade head`` on startup.
    """
    if settings.skip_migrations or engine.url.get_backend_name() == "sqlite":
        await create_schema()
        return
    if not settings.run_migrations:
        # Migrations run elsewhere (the Kubernetes migrate Job, or
        # `python -m app.migrate`); this process just serves.
        return
    # Run Alembic in a thread: it drives its own connection and must not block
    # the event loop.
    await asyncio.to_thread(_run_migrations)


def run_migrations() -> None:
    """Run Alembic ``upgrade head`` (serialized across processes by an advisory lock)."""
    _run_migrations()


def _run_migrations() -> None:
    # Import models so they register on the metadata Alembic targets.
    from app.models import models  # noqa: F401

    cfg = Config(str(_API_ROOT / "alembic.ini"))
    # Keep the app's logging: see migrations/env.py.
    cfg.attributes["configure_logger"] = False
    # The direct URL: the migration lock is session-level, which a
    # transaction-pooling PgBouncer would not preserve.
    cfg.set_main_option("sqlalchemy.url", settings.direct_database_url)
    command.upgrade(cfg, "head")


async def create_schema() -> None:
    """Create tables directly from the ORM metadata (tests / SQLite only)."""
    # Import models so they register on the metadata before create_all.
    from app.models import models  # noqa: F401

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
