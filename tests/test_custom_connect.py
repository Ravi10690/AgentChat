"""Tests for durable token refresh + token-by-reference for custom connectors.

Covers:
  - test_connect_custom_persists_no_token: connect_custom_connector stores sanitized
    (token-free) persist_config, passes live bearer token in-memory only.
  - test_connect_custom_no_tokens_returns_false: no stored tokens → returns False, no
    call to mcp_manager.connect_server.
  - test_load_saved_servers_skips_custom_oauth: MCPConnectorManager.load_saved_servers
    skips entries with {"oauth": "custom"}.
"""

import asyncio
import pytest
import pytest_asyncio
import server.core.database as db_module
from server.core.database import init_db


# ---------------------------------------------------------------------------
# Shared fixture — mirrors the pattern in test_custom_connectors_api.py
# ---------------------------------------------------------------------------

@pytest.fixture
def tmp_db_sync(tmp_path, monkeypatch):
    """Sync fixture: patch DB_PATH and init the DB in-place for sync test helpers."""
    db_file = str(tmp_path / "test.db")
    monkeypatch.setattr(db_module, "DB_PATH", db_file)

    # Patch store_mod DB_PATH too — import it fresh so we get the live module.
    import server.connectors.store as smod
    monkeypatch.setattr(smod, "DB_PATH", db_file)

    asyncio.get_event_loop().run_until_complete(init_db())
    return db_file


# ---------------------------------------------------------------------------
# Test 1 — connect_custom_connector stores token-free persist_config
# ---------------------------------------------------------------------------

def test_connect_custom_persists_no_token(tmp_db_sync, monkeypatch):
    """After a successful connect, mcp_manager.connect_server receives:
    - a live config WITH Authorization header
    - a persist_config WITHOUT any headers (oauth='custom' marker only)
    """
    import server.api.custom_connectors as cc_mod
    import server.connectors.store as smod
    import server.connectors.custom_store as cs_mod

    # Patch DB_PATH on both store modules (they may have been re-imported).
    monkeypatch.setattr(smod, "DB_PATH", tmp_db_sync)

    name = "my-svc"

    # 1. Save a connector definition.
    asyncio.get_event_loop().run_until_complete(cs_mod.save_custom_connector({
        "name": name,
        "label": "My Svc",
        "description": "",
        "mcp_url": "https://svc.example/mcp",
        "transport": "http",
        "auth_url": "https://svc.example/authorize",
        "token_url": "https://svc.example/token",
        "client_id": "cid",
        "client_secret": "csec",
        "scopes": "read",
    }))

    # 2. Store a non-expired access token so refresh_if_needed returns it immediately.
    asyncio.get_event_loop().run_until_complete(
        smod.save_tokens(name, "custom", "at", "rt", 3600, "read")
    )

    # 3. Fake MCP manager that records the exact arguments.
    connect_calls: list[dict] = []

    class FakeMCPManager:
        async def connect_server(self, n, config, persist_config=None):
            connect_calls.append({"name": n, "config": config, "persist_config": persist_config})
            return {"tools_loaded": 0, "tool_names": [], "skill_path": ""}

    monkeypatch.setattr(cc_mod, "mcp_manager", FakeMCPManager())
    monkeypatch.setattr(cc_mod, "invalidate_graph", lambda: None)
    # Patch refresh_if_needed directly on cc_mod so it uses the patched store.
    monkeypatch.setattr(cc_mod, "refresh_if_needed", smod.refresh_if_needed)

    # 4. Call connect_custom_connector.
    result = asyncio.get_event_loop().run_until_complete(cc_mod.connect_custom_connector(name))

    assert result is True
    assert len(connect_calls) == 1
    call = connect_calls[0]

    # Live config must carry the bearer token.
    assert call["config"]["headers"]["Authorization"] == "Bearer at"

    # Persist config must NOT have any headers key.
    pc = call["persist_config"]
    assert "headers" not in pc
    assert pc["oauth"] == "custom"
    assert pc["url"] == "https://svc.example/mcp"


# ---------------------------------------------------------------------------
# Test 2 — no tokens → returns False, connect_server never called
# ---------------------------------------------------------------------------

def test_connect_custom_no_tokens_returns_false(tmp_db_sync, monkeypatch):
    """When no tokens are stored, connect_custom_connector returns False and
    never calls mcp_manager.connect_server."""
    import server.api.custom_connectors as cc_mod
    import server.connectors.store as smod
    import server.connectors.custom_store as cs_mod

    monkeypatch.setattr(smod, "DB_PATH", tmp_db_sync)

    name = "no-token-svc"

    asyncio.get_event_loop().run_until_complete(cs_mod.save_custom_connector({
        "name": name,
        "label": "No Token Svc",
        "description": "",
        "mcp_url": "https://notok.example/mcp",
        "transport": "http",
        "auth_url": "https://notok.example/authorize",
        "token_url": "https://notok.example/token",
        "client_id": "cid2",
        "client_secret": "",
        "scopes": "",
    }))
    # Intentionally do NOT call save_tokens → no row in DB.

    connect_called = []

    class FakeMCPManager:
        async def connect_server(self, n, config, persist_config=None):
            connect_called.append(n)
            return {}

    monkeypatch.setattr(cc_mod, "mcp_manager", FakeMCPManager())
    monkeypatch.setattr(cc_mod, "invalidate_graph", lambda: None)
    monkeypatch.setattr(cc_mod, "refresh_if_needed", smod.refresh_if_needed)

    result = asyncio.get_event_loop().run_until_complete(cc_mod.connect_custom_connector(name))

    assert result is False
    assert connect_called == []


# ---------------------------------------------------------------------------
# Test 3 — load_saved_servers skips entries with oauth='custom'
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_load_saved_servers_skips_custom_oauth():
    """MCPConnectorManager.load_saved_servers must skip saved configs that
    carry oauth='custom' (custom connectors are reconnected separately with
    a fresh token)."""
    from agent.mcp.connector import MCPConnectorManager

    mgr = MCPConnectorManager.__new__(MCPConnectorManager)
    mgr.tools = []
    mgr._startup_done = False

    # Simulate a saved state with one custom-oauth entry and one normal entry.
    mgr.connected_servers = {
        "my-custom": {
            "url": "https://custom.example/mcp",
            "transport": "http",
            "oauth": "custom",
        },
        "normal-stdio": {
            # No url → stdio path; command is empty → skipped by the existing guard.
            "command": "",
            "args": [],
            "env": {},
            "transport": "stdio",
        },
    }

    connect_calls: list[str] = []

    async def fake_connect_server(self_inner, name, config, persist_config=None):
        connect_calls.append(name)
        return {"tools_loaded": 0, "tool_names": [], "skill_path": ""}

    # Monkeypatch connect_server on the class temporarily.
    original = MCPConnectorManager.connect_server
    MCPConnectorManager.connect_server = fake_connect_server
    try:
        await mgr.load_saved_servers()
    finally:
        MCPConnectorManager.connect_server = original

    # The custom-oauth entry must NOT have triggered a connect call.
    assert "my-custom" not in connect_calls
