import asyncio
import pytest
from fastapi.testclient import TestClient
import server.core.database as db_module
from server.core.database import init_db


@pytest.fixture
def client(tmp_path, monkeypatch):
    db_file = str(tmp_path / "test.db")
    monkeypatch.setattr(db_module, "DB_PATH", db_file)

    import server.api.connectors as api_mod

    class FakeMCPManager:
        def list_servers(self): return []
        async def connect_server(self, name, config):
            return {"name": name, "tools_loaded": 0, "tool_names": []}
        def disconnect_server(self, name): return True

    monkeypatch.setattr(api_mod, "mcp_manager", FakeMCPManager())
    monkeypatch.setattr(api_mod, "invalidate_graph", lambda: None)
    # Force discovery to "not found" so tests exercise the manual path deterministically.
    async def _no_discovery(mcp_url, redirect_uri): return None
    monkeypatch.setattr(api_mod, "discover_oauth", _no_discovery)

    asyncio.get_event_loop().run_until_complete(init_db())

    from fastapi import FastAPI
    app = FastAPI()
    from server.api.connectors import router
    app.include_router(router, prefix="/api")
    return TestClient(app)


def test_custom_without_manual_fields_needs_manual(client):
    resp = client.post("/api/connectors/custom", json={
        "label": "My Server", "mcp_url": "https://srv.example/mcp",
    })
    assert resp.status_code == 200
    assert resp.json()["needs_manual"] is True


def test_custom_with_manual_fields_is_created_and_listed(client):
    resp = client.post("/api/connectors/custom", json={
        "label": "My Server", "mcp_url": "https://srv.example/mcp",
        "auth_url": "https://srv.example/authorize",
        "token_url": "https://srv.example/token",
        "client_id": "cid", "scopes": "read",
    })
    assert resp.status_code == 200
    body = resp.json()
    assert body["name"] == "my-server"
    assert body["type"] == "custom"

    listed = client.get("/api/connectors").json()
    mine = next(c for c in listed if c["name"] == "my-server")
    assert mine["is_custom"] is True
    assert mine["status"] == "not_connected"


def test_custom_auth_url_has_pkce(client):
    client.post("/api/connectors/custom", json={
        "label": "My Server", "mcp_url": "https://srv.example/mcp",
        "auth_url": "https://srv.example/authorize",
        "token_url": "https://srv.example/token",
        "client_id": "cid", "scopes": "read",
    })
    resp = client.get("/api/connectors/my-server/auth")
    assert resp.status_code == 200
    assert "code_challenge_method=S256" in resp.json()["auth_url"]
    assert "client_id=cid" in resp.json()["auth_url"]


def test_duplicate_custom_name_conflicts(client):
    payload = {
        "label": "My Server", "mcp_url": "https://srv.example/mcp",
        "auth_url": "https://a", "token_url": "https://t",
        "client_id": "cid", "scopes": "",
    }
    assert client.post("/api/connectors/custom", json=payload).status_code == 200
    assert client.post("/api/connectors/custom", json=payload).status_code == 409


def test_delete_custom_connector(client):
    client.post("/api/connectors/custom", json={
        "label": "My Server", "mcp_url": "https://srv.example/mcp",
        "auth_url": "https://a", "token_url": "https://t",
        "client_id": "cid", "scopes": "",
    })
    assert client.delete("/api/connectors/my-server").status_code == 200
    listed = [c["name"] for c in client.get("/api/connectors").json()]
    assert "my-server" not in listed


def test_custom_dedicated_auth_url_has_pkce(client):
    """GET /api/connectors/custom/{name}/auth returns a PKCE URL with S256 and client_id."""
    client.post("/api/connectors/custom", json={
        "label": "My Server", "mcp_url": "https://srv.example/mcp",
        "auth_url": "https://srv.example/authorize",
        "token_url": "https://srv.example/token",
        "client_id": "cid", "scopes": "read",
    })
    resp = client.get("/api/connectors/custom/my-server/auth")
    assert resp.status_code == 200
    auth_url = resp.json()["auth_url"]
    assert "code_challenge_method=S256" in auth_url
    assert "client_id=cid" in auth_url

    # nonexistent connector must return 404
    assert client.get("/api/connectors/custom/nonexistent/auth").status_code == 404


def test_custom_oauth_callback_connects(client, monkeypatch):
    """OAuth callback exchanges code, saves tokens, and calls mcp_manager.connect_server."""
    # 1. Create the custom connector through the API.
    client.post("/api/connectors/custom", json={
        "label": "My Server", "mcp_url": "https://srv.example/mcp",
        "auth_url": "https://srv.example/authorize",
        "token_url": "https://srv.example/token",
        "client_id": "cid", "scopes": "read",
    })

    import server.api.custom_connectors as cc_mod
    import server.connectors.store as store_mod

    # 2a. Patch exchange_code to avoid real HTTP.
    async def _fake_exchange(token_url, client_id, client_secret, code, redirect_uri, verifier):
        return {"access_token": "at", "refresh_token": "rt", "expires_in": 3600}

    monkeypatch.setattr(cc_mod.oauth_helper, "exchange_code", _fake_exchange)

    # 2b. Patch mcp_manager in custom_connectors module to record the call.
    connect_calls = {}

    class FakeMCPManager2:
        async def connect_server(self, name, config, persist_config=None):
            connect_calls[name] = {"config": config, "persist_config": persist_config}
            return {"name": name, "tools_loaded": 0, "tool_names": []}

    monkeypatch.setattr(cc_mod, "mcp_manager", FakeMCPManager2())

    # 2c. Patch invalidate_graph in custom_connectors module to a no-op.
    monkeypatch.setattr(cc_mod, "invalidate_graph", lambda: None)

    # 2d. Ensure store.py uses the temp DB (it binds DB_PATH at import time).
    import server.core.database as db_module_ref
    monkeypatch.setattr(store_mod, "DB_PATH", db_module_ref.DB_PATH)

    # 3. Obtain a real auth URL so an OAuth `state` is persisted, then pass that
    #    state to the callback (anti-CSRF round-trip).
    from urllib.parse import urlparse, parse_qs
    auth_url = client.get("/api/connectors/custom/my-server/auth").json()["auth_url"]
    state = parse_qs(urlparse(auth_url).query)["state"][0]

    resp = client.get(f"/api/connectors/my-server/callback?code=thecode&state={state}")
    assert resp.status_code == 200
    assert "connected" in resp.text.lower()

    # 4a. Verify connect_server was called with correct name and config.
    assert "my-server" in connect_calls
    call_data = connect_calls["my-server"]
    cfg = call_data["config"]
    assert cfg["url"] == "https://srv.example/mcp"
    assert cfg["headers"]["Authorization"] == "Bearer at"

    # 4b. Verify persist_config is sanitized (no token, oauth marker present).
    persist_cfg = call_data["persist_config"]
    assert persist_cfg is not None
    assert persist_cfg["oauth"] == "custom"
    assert "headers" not in persist_cfg

    # 4c. Verify tokens were persisted via direct DB query.
    import aiosqlite

    async def _check_tokens():
        async with aiosqlite.connect(db_module_ref.DB_PATH) as db:
            db.row_factory = aiosqlite.Row
            async with db.execute(
                "SELECT * FROM connector_tokens WHERE name=?", ("my-server",)
            ) as cur:
                row = await cur.fetchone()
        return dict(row) if row else None

    row = asyncio.get_event_loop().run_until_complete(_check_tokens())
    assert row is not None
    assert row["access_token"] == "at"


def test_custom_oauth_callback_rejects_missing_state(client):
    """A callback without a valid OAuth `state` is rejected (anti-CSRF)."""
    client.post("/api/connectors/custom", json={
        "label": "My Server", "mcp_url": "https://srv.example/mcp",
        "auth_url": "https://srv.example/authorize",
        "token_url": "https://srv.example/token",
        "client_id": "cid", "scopes": "read",
    })
    # No state param at all.
    resp = client.get("/api/connectors/my-server/callback?code=thecode")
    assert resp.status_code == 400
    assert "csrf" in resp.text.lower()
    # A forged/unknown state is also rejected.
    resp = client.get("/api/connectors/my-server/callback?code=thecode&state=forged")
    assert resp.status_code == 400
