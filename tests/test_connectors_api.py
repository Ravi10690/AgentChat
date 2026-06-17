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
        def list_servers(self):
            return []

        async def connect_server(self, name, config):
            return {"name": name, "tools_loaded": 0, "tool_names": []}

        def disconnect_server(self, name):
            return True

    monkeypatch.setattr(api_mod, "mcp_manager", FakeMCPManager())
    monkeypatch.setattr(api_mod, "invalidate_graph", lambda: None)

    asyncio.get_event_loop().run_until_complete(init_db())

    from fastapi import FastAPI
    app = FastAPI()
    from server.api.connectors import router
    app.include_router(router, prefix="/api")
    return TestClient(app)


def test_list_connectors_returns_all_catalog(client):
    resp = client.get("/api/connectors")
    assert resp.status_code == 200
    data = resp.json()
    names = [c["name"] for c in data]
    assert "gmail" in names
    assert "github" in names
    assert len(data) == 5


def test_list_connectors_includes_mcp_package(client):
    resp = client.get("/api/connectors")
    github = next(c for c in resp.json() if c["name"] == "github")
    assert "mcp_package" in github
    assert github["mcp_package"] == "@modelcontextprotocol/server-github"


def test_list_connectors_not_connected_by_default(client):
    resp = client.get("/api/connectors")
    gmail = next(c for c in resp.json() if c["name"] == "gmail")
    assert gmail["status"] in ("not_connected", "setup_required")


def test_auth_url_for_unknown_connector(client):
    resp = client.get("/api/connectors/nonexistent/auth")
    assert resp.status_code == 404


def test_auth_url_for_npm_connector(client):
    resp = client.get("/api/connectors/github/auth")
    assert resp.status_code == 400


def test_disconnect_unknown_connector(client):
    resp = client.delete("/api/connectors/nonexistent")
    assert resp.status_code == 404


def test_disconnect_known_connector(client):
    resp = client.delete("/api/connectors/github")
    assert resp.status_code == 200
    assert resp.json()["ok"] is True
