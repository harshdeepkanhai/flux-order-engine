"""Shared fixtures for integration tests that need a real Postgres.

These are skipped automatically when Docker is unavailable (e.g. a laptop with no
daemon running) so the unit suite always stays green.
"""

from collections.abc import AsyncIterator

import pytest
from sqlalchemy.ext.asyncio import AsyncEngine

from flux.adapters.db.session import init_db, make_engine

testcontainers = pytest.importorskip("testcontainers.postgres")


@pytest.fixture(scope="session")
def pg_dsn() -> AsyncIterator[str]:
    from testcontainers.postgres import PostgresContainer

    try:
        container = PostgresContainer("postgres:17", driver="asyncpg")
        container.start()
    except Exception as exc:
        pytest.skip(f"Docker not available for integration tests: {exc}")

    try:
        yield container.get_connection_url()
    finally:
        container.stop()


@pytest.fixture
async def engine(pg_dsn: str) -> AsyncIterator[AsyncEngine]:
    eng = make_engine(pg_dsn)
    await init_db(eng)
    yield eng
    await eng.dispose()
