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


@pytest.mark.asyncio
async def test_save_and_get_custom_connector(tmp_db):
    from server.connectors.custom_store import save_custom_connector, get_custom_connector
    await save_custom_connector({
        "name": "linear", "label": "Linear", "description": "issues",
        "mcp_url": "https://mcp.linear.app/sse", "transport": "sse",
        "auth_url": "https://linear.app/oauth/authorize",
        "token_url": "https://api.linear.app/oauth/token",
        "client_id": "cid", "client_secret": "sec", "scopes": "read write",
    })
    row = await get_custom_connector("linear")
    assert row is not None
    assert row["mcp_url"] == "https://mcp.linear.app/sse"
    assert row["client_id"] == "cid"
    assert row["created_at"] > 0


@pytest.mark.asyncio
async def test_list_and_delete_custom_connector(tmp_db):
    from server.connectors.custom_store import (
        save_custom_connector, list_custom_connectors, delete_custom_connector,
    )
    base = {
        "label": "X", "description": "", "mcp_url": "https://x",
        "transport": "http", "auth_url": "https://a", "token_url": "https://t",
        "client_id": "c", "client_secret": "", "scopes": "",
    }
    await save_custom_connector({**base, "name": "one"})
    await save_custom_connector({**base, "name": "two"})
    names = [c["name"] for c in await list_custom_connectors()]
    assert set(names) == {"one", "two"}
    assert await delete_custom_connector("one") is True
    assert await delete_custom_connector("one") is False
    names = [c["name"] for c in await list_custom_connectors()]
    assert names == ["two"]
