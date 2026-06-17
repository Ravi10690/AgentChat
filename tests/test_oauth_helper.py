import base64
import hashlib
from urllib.parse import urlparse, parse_qs

import pytest


def test_make_pkce_challenge_is_s256_of_verifier():
    from server.connectors.oauth import make_pkce
    verifier, challenge = make_pkce()
    assert 43 <= len(verifier) <= 128
    expected = base64.urlsafe_b64encode(
        hashlib.sha256(verifier.encode()).digest()
    ).rstrip(b"=").decode()
    assert challenge == expected


def test_build_auth_url_contains_pkce_and_scopes():
    from server.connectors.oauth import build_auth_url
    url = build_auth_url(
        "https://prov/authorize", "cid", "http://localhost/cb",
        ["read", "write"], "chal123",
    )
    q = parse_qs(urlparse(url).query)
    assert q["client_id"] == ["cid"]
    assert q["code_challenge"] == ["chal123"]
    assert q["code_challenge_method"] == ["S256"]
    assert q["response_type"] == ["code"]
    assert q["scope"] == ["read write"]
    assert q["redirect_uri"] == ["http://localhost/cb"]


@pytest.mark.asyncio
async def test_exchange_code_posts_grant(monkeypatch):
    from server.connectors import oauth
    captured = {}

    class FakeResp:
        status_code = 200
        def raise_for_status(self): pass
        def json(self): return {"access_token": "at", "refresh_token": "rt", "expires_in": 3600}

    class FakeClient:
        async def __aenter__(self): return self
        async def __aexit__(self, *a): pass
        async def post(self, url, data=None):
            captured["url"] = url
            captured["data"] = data
            return FakeResp()

    monkeypatch.setattr(oauth.httpx, "AsyncClient", lambda *a, **k: FakeClient())
    result = await oauth.exchange_code(
        "https://prov/token", "cid", "sec", "thecode",
        "http://localhost/cb", "verifier123",
    )
    assert result["access_token"] == "at"
    assert captured["url"] == "https://prov/token"
    assert captured["data"]["grant_type"] == "authorization_code"
    assert captured["data"]["code"] == "thecode"
    assert captured["data"]["code_verifier"] == "verifier123"
    assert captured["data"]["client_id"] == "cid"
    assert captured["data"]["client_secret"] == "sec"


@pytest.mark.asyncio
async def test_refresh_access_token_posts_grant(monkeypatch):
    from server.connectors import oauth
    captured = {}

    class FakeResp:
        status_code = 200
        def raise_for_status(self): pass
        def json(self): return {"access_token": "new_at", "expires_in": 3600}

    class FakeClient:
        async def __aenter__(self): return self
        async def __aexit__(self, *a): pass
        async def post(self, url, data=None):
            captured["url"] = url
            captured["data"] = data
            return FakeResp()

    monkeypatch.setattr(oauth.httpx, "AsyncClient", lambda *a, **k: FakeClient())
    result = await oauth.refresh_access_token(
        "https://prov/token", "cid", "sec", "refresh123",
    )
    assert result["access_token"] == "new_at"
    assert captured["url"] == "https://prov/token"
    assert captured["data"]["grant_type"] == "refresh_token"
    assert captured["data"]["refresh_token"] == "refresh123"
    assert captured["data"]["client_id"] == "cid"
    assert captured["data"]["client_secret"] == "sec"


@pytest.mark.asyncio
async def test_refresh_access_token_omits_empty_client_secret(monkeypatch):
    from server.connectors import oauth
    captured = {}

    class FakeResp:
        status_code = 200
        def raise_for_status(self): pass
        def json(self): return {"access_token": "new_at", "expires_in": 3600}

    class FakeClient:
        async def __aenter__(self): return self
        async def __aexit__(self, *a): pass
        async def post(self, url, data=None):
            captured["url"] = url
            captured["data"] = data
            return FakeResp()

    monkeypatch.setattr(oauth.httpx, "AsyncClient", lambda *a, **k: FakeClient())
    result = await oauth.refresh_access_token(
        "https://prov/token", "cid", "", "refresh123",
    )
    assert result["access_token"] == "new_at"
    assert "client_secret" not in captured["data"]
