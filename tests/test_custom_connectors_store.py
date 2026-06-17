import aiosqlite
import pytest


@pytest.mark.asyncio
async def test_custom_connectors_table_created(tmp_db):
    """custom_connectors table must exist after init_db."""
    async with aiosqlite.connect(tmp_db) as db:
        async with db.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name='custom_connectors'"
        ) as cur:
            row = await cur.fetchone()
    assert row is not None, "custom_connectors table was not created"
