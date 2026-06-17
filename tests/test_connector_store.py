import time
import pytest
import aiosqlite
import server.core.database as db_module


@pytest.mark.asyncio
async def test_connector_tokens_table_created(tmp_db):
    """connector_tokens table must exist after init_db."""
    async with aiosqlite.connect(tmp_db) as db:
        async with db.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name='connector_tokens'"
        ) as cur:
            row = await cur.fetchone()
    assert row is not None, "connector_tokens table was not created"


@pytest.mark.asyncio
async def test_save_and_get_tokens(tmp_db):
    from server.connectors.store import save_tokens, get_tokens
    await save_tokens("gmail", "google", "acc123", "ref456", 3600, "scope1 scope2")
    result = await get_tokens("gmail")
    assert result is not None
    assert result["access_token"] == "acc123"
    assert result["refresh_token"] == "ref456"
    assert result["provider"] == "google"
    assert result["scopes"] == "scope1 scope2"
    assert result["expires_at"] > time.time()


@pytest.mark.asyncio
async def test_save_tokens_upserts(tmp_db):
    from server.connectors.store import save_tokens, get_tokens
    await save_tokens("gmail", "google", "old_token", "ref", 3600, "")
    await save_tokens("gmail", "google", "new_token", "ref", 3600, "")
    result = await get_tokens("gmail")
    assert result["access_token"] == "new_token"


@pytest.mark.asyncio
async def test_get_tokens_missing(tmp_db):
    from server.connectors.store import get_tokens
    result = await get_tokens("nonexistent")
    assert result is None


@pytest.mark.asyncio
async def test_delete_tokens(tmp_db):
    from server.connectors.store import save_tokens, get_tokens, delete_tokens
    await save_tokens("gmail", "google", "acc", "ref", 3600, "")
    deleted = await delete_tokens("gmail")
    assert deleted is True
    assert await get_tokens("gmail") is None


@pytest.mark.asyncio
async def test_delete_missing_returns_false(tmp_db):
    from server.connectors.store import delete_tokens
    deleted = await delete_tokens("nonexistent")
    assert deleted is False


@pytest.mark.asyncio
async def test_list_connected(tmp_db):
    from server.connectors.store import save_tokens, list_connected
    await save_tokens("gmail", "google", "a", "b", 3600, "")
    await save_tokens("google-calendar", "google", "c", "d", 3600, "")
    names = await list_connected()
    assert set(names) == {"gmail", "google-calendar"}
