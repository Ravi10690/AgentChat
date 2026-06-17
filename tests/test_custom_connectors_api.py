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
