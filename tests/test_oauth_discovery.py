import pytest


class _Resp:
    def __init__(self, status, payload):
        self.status_code = status
        self._payload = payload
    def json(self): return self._payload


def _make_client(routes):
    """routes: dict[url] -> _Resp for GET; ('POST', url) -> _Resp for POST."""
    class FakeClient:
        async def __aenter__(self): return self
        async def __aexit__(self, *a): pass
        async def get(self, url):
            if url in routes:
                return routes[url]
            return _Resp(404, {})
        async def post(self, url, json=None):
            key = ("POST", url)
            if key in routes:
                return routes[key]
            return _Resp(404, {})
    return FakeClient()


@pytest.mark.asyncio
async def test_discover_returns_none_when_no_metadata(monkeypatch):
    from server.connectors import discovery
    monkeypatch.setattr(
        discovery.httpx, "AsyncClient", lambda *a, **k: _make_client({})
    )
    result = await discovery.discover_oauth("https://srv.example/mcp", "http://localhost/cb")
    assert result is None


@pytest.mark.asyncio
async def test_discover_full_flow_with_dcr(monkeypatch):
    from server.connectors import discovery
    routes = {
        "https://srv.example/.well-known/oauth-protected-resource":
            _Resp(200, {"authorization_servers": ["https://as.example"]}),
        "https://as.example/.well-known/oauth-authorization-server":
            _Resp(200, {
                "authorization_endpoint": "https://as.example/authorize",
                "token_endpoint": "https://as.example/token",
                "registration_endpoint": "https://as.example/register",
                "scopes_supported": ["read", "write"],
            }),
        ("POST", "https://as.example/register"):
            _Resp(201, {"client_id": "dcr-cid", "client_secret": "dcr-sec"}),
    }
    monkeypatch.setattr(
        discovery.httpx, "AsyncClient", lambda *a, **k: _make_client(routes)
    )
    result = await discovery.discover_oauth("https://srv.example/mcp", "http://localhost/cb")
    assert result == {
        "auth_url": "https://as.example/authorize",
        "token_url": "https://as.example/token",
        "client_id": "dcr-cid",
        "client_secret": "dcr-sec",
        "scopes": ["read", "write"],
    }
