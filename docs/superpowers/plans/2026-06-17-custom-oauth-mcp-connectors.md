# Custom OAuth MCP Connectors Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Let users add an arbitrary remote MCP server URL that authenticates via OAuth — auto-discovering the OAuth endpoints when the server advertises them (MCP spec), and falling back to a manual OAuth form when it doesn't.

**Architecture:** A new "custom connector" kind persisted in a SQLite table (`custom_connectors`), reusing the existing `connector_tokens` table and OAuth callback machinery. The Google-hardcoded OAuth logic in `server/api/connectors.py` is extracted into a generic, endpoint-driven helper (`server/connectors/oauth.py`) shared by catalog-Google and custom connectors. A discovery helper (`server/connectors/discovery.py`) probes `/.well-known` metadata and attempts Dynamic Client Registration. The frontend gains an "Add custom connector" form; once created, custom OAuth connectors reuse the existing connect+poll flow.

**Tech Stack:** Python 3.13 · FastAPI · httpx · aiosqlite · pytest / pytest-asyncio · React 18 · TypeScript · Tailwind

## Global Constraints

- Every file must stay **under 300 lines** (project rule).
- No UI imports inside `agent/`.
- `ARCHITECTURE.md` must be updated after code changes (structure, env vars, endpoints).
- OAuth uses **PKCE (S256) always**; `client_secret` is optional (empty string for public clients from DCR).
- MCP connection uses transport `http` (Streamable HTTP) by default, `sse` allowed.
- Tests import `server.connectors.*` / `server.api.*` modules **inside** the test function (after the DB path is patched), matching the existing pattern in `tests/test_connector_store.py`.
- Run tests with: `uv run pytest <path> -v`

---

### Task 1: `custom_connectors` DB table

**Files:**
- Modify: `server/core/database.py:24-48`
- Test: `tests/test_custom_connectors_store.py` (create)

**Interfaces:**
- Produces: a `custom_connectors` table created by `init_db()` with columns
  `name TEXT PRIMARY KEY, label TEXT, description TEXT, mcp_url TEXT, transport TEXT,
  auth_url TEXT, token_url TEXT, client_id TEXT, client_secret TEXT, scopes TEXT, created_at REAL`.

- [ ] **Step 1: Write the failing test**

Create `tests/test_custom_connectors_store.py`:

```python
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
```

- [ ] **Step 2: Run test to verify it fails**

Run: `uv run pytest tests/test_custom_connectors_store.py::test_custom_connectors_table_created -v`
Expected: FAIL (table does not exist)

- [ ] **Step 3: Add the table DDL and create it in `init_db`**

In `server/core/database.py`, after the `_CREATE_CONNECTOR_TOKENS` block (line 34), add:

```python
_CREATE_CUSTOM_CONNECTORS = """
CREATE TABLE IF NOT EXISTS custom_connectors (
    name          TEXT PRIMARY KEY,
    label         TEXT NOT NULL,
    description   TEXT NOT NULL DEFAULT '',
    mcp_url       TEXT NOT NULL,
    transport     TEXT NOT NULL DEFAULT 'http',
    auth_url      TEXT NOT NULL,
    token_url     TEXT NOT NULL,
    client_id     TEXT NOT NULL,
    client_secret TEXT NOT NULL DEFAULT '',
    scopes        TEXT NOT NULL DEFAULT '',
    created_at    REAL NOT NULL
)
"""
```

In `init_db()`, after `await db.execute(_CREATE_CONNECTOR_TOKENS)` (line 40), add:

```python
        await db.execute(_CREATE_CUSTOM_CONNECTORS)
```

- [ ] **Step 4: Run test to verify it passes**

Run: `uv run pytest tests/test_custom_connectors_store.py -v`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add server/core/database.py tests/test_custom_connectors_store.py
git commit -m "feat: add custom_connectors table"
```

---

### Task 2: Custom connector store helpers

**Files:**
- Create: `server/connectors/custom_store.py`
- Test: `tests/test_custom_connectors_store.py` (extend)

**Interfaces:**
- Consumes: `custom_connectors` table (Task 1), `DB_PATH` from `server.core.database`.
- Produces:
  - `async def save_custom_connector(defn: dict) -> None` — upsert; `defn` keys match the
    table columns except `created_at` (set automatically).
  - `async def get_custom_connector(name: str) -> dict | None`
  - `async def list_custom_connectors() -> list[dict]`
  - `async def delete_custom_connector(name: str) -> bool`

- [ ] **Step 1: Write the failing tests**

Append to `tests/test_custom_connectors_store.py`:

```python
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
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `uv run pytest tests/test_custom_connectors_store.py -v`
Expected: FAIL (`ModuleNotFoundError: server.connectors.custom_store`)

- [ ] **Step 3: Implement `custom_store.py`**

Create `server/connectors/custom_store.py`:

```python
"""CRUD for user-added custom OAuth MCP connectors."""

import time
from typing import Optional

import aiosqlite

from ..core.database import DB_PATH

_COLUMNS = (
    "name", "label", "description", "mcp_url", "transport",
    "auth_url", "token_url", "client_id", "client_secret", "scopes",
)


async def save_custom_connector(defn: dict) -> None:
    """Upsert a custom connector definition (created_at set on first insert)."""
    values = [defn[c] for c in _COLUMNS] + [time.time()]
    placeholders = ", ".join("?" for _ in range(len(_COLUMNS) + 1))
    updates = ", ".join(f"{c} = excluded.{c}" for c in _COLUMNS if c != "name")
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(
            f"INSERT INTO custom_connectors ({', '.join(_COLUMNS)}, created_at) "
            f"VALUES ({placeholders}) "
            f"ON CONFLICT(name) DO UPDATE SET {updates}",
            values,
        )
        await db.commit()


async def get_custom_connector(name: str) -> Optional[dict]:
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute(
            "SELECT * FROM custom_connectors WHERE name=?", (name,)
        ) as cur:
            row = await cur.fetchone()
    return dict(row) if row else None


async def list_custom_connectors() -> list[dict]:
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute(
            "SELECT * FROM custom_connectors ORDER BY created_at"
        ) as cur:
            rows = await cur.fetchall()
    return [dict(r) for r in rows]


async def delete_custom_connector(name: str) -> bool:
    async with aiosqlite.connect(DB_PATH) as db:
        cur = await db.execute(
            "DELETE FROM custom_connectors WHERE name=?", (name,)
        )
        await db.commit()
        return cur.rowcount > 0
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `uv run pytest tests/test_custom_connectors_store.py -v`
Expected: PASS (all)

- [ ] **Step 5: Commit**

```bash
git add server/connectors/custom_store.py tests/test_custom_connectors_store.py
git commit -m "feat: add custom connector store helpers"
```

---

### Task 3: Generic OAuth helper (PKCE, auth URL, token exchange, refresh)

**Files:**
- Create: `server/connectors/oauth.py`
- Test: `tests/test_oauth_helper.py` (create)

**Interfaces:**
- Produces:
  - `def make_pkce() -> tuple[str, str]` — returns `(code_verifier, code_challenge)`; challenge is S256.
  - `def build_auth_url(auth_url, client_id, redirect_uri, scopes, code_challenge, extra=None) -> str`
  - `async def exchange_code(token_url, client_id, client_secret, code, redirect_uri, code_verifier) -> dict`
    — POSTs the authorization-code grant, returns the parsed token JSON.
  - `async def refresh_access_token(token_url, client_id, client_secret, refresh_token) -> dict`
    — POSTs the refresh-token grant, returns parsed token JSON; raises `httpx.HTTPStatusError` on failure.

- [ ] **Step 1: Write the failing tests**

Create `tests/test_oauth_helper.py`:

```python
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
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `uv run pytest tests/test_oauth_helper.py -v`
Expected: FAIL (`ModuleNotFoundError: server.connectors.oauth`)

- [ ] **Step 3: Implement `oauth.py`**

Create `server/connectors/oauth.py`:

```python
"""Generic OAuth2 + PKCE helpers, driven by per-connector endpoints.

Shared by catalog (Google) and custom connectors. No provider constants here —
authorization/token URLs are always passed in by the caller.
"""

import base64
import hashlib
import secrets
from urllib.parse import urlencode

import httpx


def make_pkce() -> tuple[str, str]:
    """Return (code_verifier, code_challenge) using the S256 method."""
    verifier = base64.urlsafe_b64encode(secrets.token_bytes(48)).rstrip(b"=").decode()
    challenge = base64.urlsafe_b64encode(
        hashlib.sha256(verifier.encode()).digest()
    ).rstrip(b"=").decode()
    return verifier, challenge


def build_auth_url(
    auth_url: str,
    client_id: str,
    redirect_uri: str,
    scopes: list[str],
    code_challenge: str,
    extra: dict | None = None,
) -> str:
    params = {
        "client_id": client_id,
        "redirect_uri": redirect_uri,
        "response_type": "code",
        "scope": " ".join(scopes),
        "code_challenge": code_challenge,
        "code_challenge_method": "S256",
        "access_type": "offline",
        "prompt": "consent",
    }
    if extra:
        params.update(extra)
    return f"{auth_url}?{urlencode(params)}"


async def exchange_code(
    token_url: str,
    client_id: str,
    client_secret: str,
    code: str,
    redirect_uri: str,
    code_verifier: str,
) -> dict:
    data = {
        "grant_type": "authorization_code",
        "client_id": client_id,
        "code": code,
        "redirect_uri": redirect_uri,
        "code_verifier": code_verifier,
    }
    if client_secret:
        data["client_secret"] = client_secret
    async with httpx.AsyncClient() as http:
        resp = await http.post(token_url, data=data)
        resp.raise_for_status()
        return resp.json()


async def refresh_access_token(
    token_url: str,
    client_id: str,
    client_secret: str,
    refresh_token: str,
) -> dict:
    data = {
        "grant_type": "refresh_token",
        "client_id": client_id,
        "refresh_token": refresh_token,
    }
    if client_secret:
        data["client_secret"] = client_secret
    async with httpx.AsyncClient() as http:
        resp = await http.post(token_url, data=data)
        resp.raise_for_status()
        return resp.json()
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `uv run pytest tests/test_oauth_helper.py -v`
Expected: PASS (all)

- [ ] **Step 5: Commit**

```bash
git add server/connectors/oauth.py tests/test_oauth_helper.py
git commit -m "feat: add generic OAuth2 + PKCE helper"
```

---

### Task 4: OAuth metadata discovery + Dynamic Client Registration

**Files:**
- Create: `server/connectors/discovery.py`
- Test: `tests/test_oauth_discovery.py` (create)

**Interfaces:**
- Consumes: nothing internal (pure httpx).
- Produces:
  - `async def discover_oauth(mcp_url: str, redirect_uri: str) -> dict | None` — returns
    `{"auth_url": str, "token_url": str, "client_id": str, "client_secret": str, "scopes": list[str]}`
    when the server advertises OAuth metadata (and DCR succeeds / a client is registrable),
    else `None` so the caller falls back to the manual form.

- [ ] **Step 1: Write the failing tests**

Create `tests/test_oauth_discovery.py`:

```python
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
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `uv run pytest tests/test_oauth_discovery.py -v`
Expected: FAIL (`ModuleNotFoundError: server.connectors.discovery`)

- [ ] **Step 3: Implement `discovery.py`**

Create `server/connectors/discovery.py`:

```python
"""OAuth metadata discovery (.well-known) + Dynamic Client Registration (RFC 7591).

Returns None whenever the remote server doesn't expose enough metadata to run
an automated OAuth flow, signalling the caller to use the manual form instead.
"""

from urllib.parse import urlparse

import httpx

from agent.logger import get_logger

log = get_logger("server.oauth_discovery")


def _origin(url: str) -> str:
    p = urlparse(url)
    return f"{p.scheme}://{p.netloc}"


async def _get_json(http: httpx.AsyncClient, url: str) -> dict | None:
    try:
        resp = await http.get(url)
        if resp.status_code == 200:
            return resp.json()
    except Exception as exc:  # network / parse errors → treat as absent
        log.info("discovery GET %s failed: %s", url, exc)
    return None


async def _register_client(
    http: httpx.AsyncClient, registration_endpoint: str, redirect_uri: str
) -> tuple[str, str] | None:
    body = {
        "client_name": "agent-chatbot",
        "redirect_uris": [redirect_uri],
        "grant_types": ["authorization_code", "refresh_token"],
        "response_types": ["code"],
        "token_endpoint_auth_method": "none",
    }
    try:
        resp = await http.post(registration_endpoint, json=body)
        if resp.status_code in (200, 201):
            data = resp.json()
            return data.get("client_id", ""), data.get("client_secret", "")
    except Exception as exc:
        log.info("DCR failed at %s: %s", registration_endpoint, exc)
    return None


async def discover_oauth(mcp_url: str, redirect_uri: str) -> dict | None:
    """Probe .well-known metadata + DCR. Returns config dict or None."""
    origin = _origin(mcp_url)
    async with httpx.AsyncClient(timeout=10.0, follow_redirects=True) as http:
        # 1. Protected Resource Metadata → which authorization server(s) to use
        prm = await _get_json(
            http, f"{origin}/.well-known/oauth-protected-resource"
        )
        as_origins = (prm or {}).get("authorization_servers") or [origin]

        # 2. Authorization Server Metadata
        meta = None
        for as_url in as_origins:
            meta = await _get_json(
                http, f"{_origin(as_url)}/.well-known/oauth-authorization-server"
            )
            if meta:
                break
        if not meta or not meta.get("authorization_endpoint") or not meta.get("token_endpoint"):
            return None

        # 3. Dynamic Client Registration (required — we have no pre-set client)
        reg_ep = meta.get("registration_endpoint")
        if not reg_ep:
            return None
        creds = await _register_client(http, reg_ep, redirect_uri)
        if not creds or not creds[0]:
            return None

        return {
            "auth_url": meta["authorization_endpoint"],
            "token_url": meta["token_endpoint"],
            "client_id": creds[0],
            "client_secret": creds[1],
            "scopes": meta.get("scopes_supported") or [],
        }
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `uv run pytest tests/test_oauth_discovery.py -v`
Expected: PASS (both)

- [ ] **Step 5: Commit**

```bash
git add server/connectors/discovery.py tests/test_oauth_discovery.py
git commit -m "feat: add OAuth metadata discovery + dynamic client registration"
```

---

### Task 5: Request models + custom connector API endpoints

**Files:**
- Modify: `server/core/models.py:36` (add models)
- Modify: `server/api/connectors.py` (add endpoints, generalize callback/list/delete, use `oauth.py`)
- Test: `tests/test_custom_connectors_api.py` (create)

**Interfaces:**
- Consumes: `custom_store` (Task 2), `oauth` (Task 3), `discovery` (Task 4), existing
  `save_tokens`, `refresh_if_needed` (Task 6 generalizes refresh), `mcp_manager`.
- Produces:
  - `POST /api/connectors/custom` body `AddCustomConnectorRequest`; returns either
    `{"needs_manual": true, "name": <slug>}` (discovery failed, no manual fields supplied)
    or `{"name", "label", "type": "custom", "status": "not_connected", ...}` (created).
  - `GET /api/connectors/custom/{name}/auth` → `{"auth_url": str}` (PKCE).
  - existing `GET /api/connectors/{name}/callback` generalized to handle custom connectors.
  - `GET /api/connectors` returns custom rows merged in with `"is_custom": true`.
  - `DELETE /api/connectors/{name}` also removes a custom-connector row.

- [ ] **Step 1: Add request models**

In `server/core/models.py`, after `RemoteConnectRequest` (line 39), add:

```python
class AddCustomConnectorRequest(BaseModel):
    label: str
    mcp_url: str
    description: str = ""
    transport: str = "http"
    # Manual OAuth fields — used only when auto-discovery fails / is skipped:
    auth_url: str = ""
    token_url: str = ""
    client_id: str = ""
    client_secret: str = ""
    scopes: str = ""
```

- [ ] **Step 2: Write the failing tests**

Create `tests/test_custom_connectors_api.py`. This reuses the `client` fixture style from
`tests/test_connectors_api.py` (copy it, then add custom-store-specific tests):

```python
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
```

- [ ] **Step 3: Run tests to verify they fail**

Run: `uv run pytest tests/test_custom_connectors_api.py -v`
Expected: FAIL (endpoints/`discover_oauth` import not present)

- [ ] **Step 4: Wire imports + a slug helper into `connectors.py`**

In `server/api/connectors.py`, update the imports block (after line 18) to add:

```python
import re

from ..core.models import RemoteConnectRequest, AddCustomConnectorRequest
from ..connectors.custom_store import (
    save_custom_connector, get_custom_connector,
    list_custom_connectors, delete_custom_connector,
)
from ..connectors.discovery import discover_oauth
from ..connectors import oauth as oauth_helper

# In-memory PKCE verifiers keyed by connector name (cleared on callback).
_PKCE_VERIFIERS: dict[str, str] = {}


def _slugify(label: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", label.strip().lower()).strip("-")
    return slug or "connector"


async def _custom_mcp_config(defn: dict, access_token: str) -> dict:
    return {
        "url": defn["mcp_url"],
        "transport": defn.get("transport", "http"),
        "headers": {"Authorization": f"Bearer {access_token}"},
    }
```

(Keep the existing `from ..core.models import RemoteConnectRequest` line replaced by the
combined import above — do not import `RemoteConnectRequest` twice.)

- [ ] **Step 5: Add the `POST /connectors/custom` endpoint**

In `server/api/connectors.py`, add (e.g. before `disconnect_connector`):

```python
@router.post("/connectors/custom")
async def add_custom_connector(req: AddCustomConnectorRequest):
    """Create a custom OAuth MCP connector via auto-discovery or manual fields."""
    name = _slugify(req.label)
    if CATALOG_BY_NAME.get(name) or await get_custom_connector(name):
        raise HTTPException(status_code=409, detail=f"Connector '{name}' already exists")

    redirect_uri = f"{_REDIRECT_BASE}/{name}/callback"
    discovered = await discover_oauth(req.mcp_url, redirect_uri)

    if discovered:
        oauth_cfg = discovered
    elif req.auth_url and req.token_url and req.client_id:
        oauth_cfg = {
            "auth_url": req.auth_url,
            "token_url": req.token_url,
            "client_id": req.client_id,
            "client_secret": req.client_secret,
            "scopes": req.scopes.split() if req.scopes else [],
        }
    else:
        # Hybrid fallback: tell the UI to reveal the manual OAuth fields.
        return {"needs_manual": True, "name": name}

    defn = {
        "name": name,
        "label": req.label,
        "description": req.description,
        "mcp_url": req.mcp_url,
        "transport": req.transport,
        "auth_url": oauth_cfg["auth_url"],
        "token_url": oauth_cfg["token_url"],
        "client_id": oauth_cfg["client_id"],
        "client_secret": oauth_cfg["client_secret"],
        "scopes": " ".join(oauth_cfg["scopes"]),
    }
    await save_custom_connector(defn)
    return {
        "name": name, "label": req.label, "description": req.description,
        "type": "custom", "status": "not_connected", "is_custom": True,
    }
```

- [ ] **Step 6: Add the `GET /connectors/custom/{name}/auth` endpoint**

```python
@router.get("/connectors/custom/{name}/auth")
async def get_custom_auth_url(name: str):
    """Build the PKCE authorization URL for a custom connector."""
    defn = await get_custom_connector(name)
    if not defn:
        raise HTTPException(status_code=404, detail=f"Unknown custom connector '{name}'")

    verifier, challenge = oauth_helper.make_pkce()
    _PKCE_VERIFIERS[name] = verifier
    auth_url = oauth_helper.build_auth_url(
        defn["auth_url"],
        defn["client_id"],
        f"{_REDIRECT_BASE}/{name}/callback",
        defn["scopes"].split() if defn["scopes"] else [],
        challenge,
    )
    return {"auth_url": auth_url}
```

- [ ] **Step 7: Generalize the callback to handle custom connectors**

In `oauth_callback` (currently line 105), at the very top after the `error` check,
branch to a custom handler. Insert before the `defn = CATALOG_BY_NAME.get(name)` lookup:

```python
    custom = await get_custom_connector(name)
    if custom:
        return await _custom_oauth_callback(custom, code)
```

Then add the helper function `_custom_oauth_callback`:

```python
async def _custom_oauth_callback(defn: dict, code: str | None):
    name = defn["name"]
    verifier = _PKCE_VERIFIERS.pop(name, "")
    try:
        data = await oauth_helper.exchange_code(
            defn["token_url"], defn["client_id"], defn["client_secret"],
            code or "", f"{_REDIRECT_BASE}/{name}/callback", verifier,
        )
    except Exception as exc:
        log.error("Token exchange failed for custom %s: %s", name, exc)
        return HTMLResponse(
            "<h1>Token exchange failed. Check server logs.</h1>"
            "<script>window.close()</script>",
            status_code=500,
        )

    await save_tokens(
        name, "custom", data["access_token"],
        data.get("refresh_token", ""), data.get("expires_in", 3600),
        defn["scopes"],
    )
    try:
        config = await _custom_mcp_config(defn, data["access_token"])
        await mcp_manager.connect_server(name, config)
        invalidate_graph()
        log.info("Custom connector %s connected via OAuth", name)
    except Exception as exc:
        log.warning("MCP server failed for custom %s: %s", name, exc)

    return HTMLResponse(
        f"<h1>✓ {defn['label']} connected!</h1>"
        "<p>You can close this tab.</p>"
        "<script>window.close()</script>"
    )
```

- [ ] **Step 8: Merge custom rows into `list_connectors` and generalize delete**

In `list_connectors` (line 51), build the catalog list into a variable `result`, then append
custom connectors. Replace the `return [ ... ]` with:

```python
    result = [
        {
            "name": defn["name"], "label": defn["label"],
            "description": defn["description"], "type": defn["type"],
            "status": _connector_status(defn, connected_oauth, mcp_names, reauth_names),
            "tool_count": _tool_count(defn, mcp_servers),
            "missing_env_keys": _missing_env_keys(defn),
            "mcp_package": defn["mcp_package"], "default_args": defn["default_args"],
            "env_keys": defn["env_keys"], "url": defn.get("url", ""),
            "is_custom": False,
        }
        for defn in CATALOG
    ]
    for cdef in await list_custom_connectors():
        is_conn = cdef["name"] in connected_oauth
        status = ("needs_reauth" if cdef["name"] in reauth_names
                  else "connected" if is_conn else "not_connected")
        result.append({
            "name": cdef["name"], "label": cdef["label"],
            "description": cdef["description"], "type": "custom",
            "status": status, "tool_count": _tool_count(cdef, mcp_servers),
            "missing_env_keys": [], "mcp_package": "", "default_args": [],
            "env_keys": [], "url": cdef["mcp_url"], "is_custom": True,
        })
    return result
```

In `disconnect_connector` (line 210), change the unknown-connector guard so custom names are
accepted, and delete the row. Replace its body with:

```python
    defn = CATALOG_BY_NAME.get(name)
    custom = await get_custom_connector(name)
    if not defn and not custom:
        raise HTTPException(status_code=404, detail=f"Unknown connector '{name}'")

    await delete_tokens(name)
    if custom:
        await delete_custom_connector(name)
    mcp_manager.disconnect_server(name)
    invalidate_graph()
    return {"ok": True}
```

- [ ] **Step 9: Run tests to verify they pass**

Run: `uv run pytest tests/test_custom_connectors_api.py tests/test_connectors_api.py -v`
Expected: PASS (new tests pass; existing connector tests still pass)

- [ ] **Step 10: Check file size and split if needed**

Run: `wc -l server/api/connectors.py`
If over 300 lines, move `_custom_oauth_callback`, `add_custom_connector`,
`get_custom_auth_url`, and the `_PKCE_VERIFIERS`/`_slugify`/`_custom_mcp_config` helpers into a
new `server/api/custom_connectors.py` router (prefix `/api`) and include it in
`server/main.py` alongside the existing connectors router. Re-run the tests after splitting.

- [ ] **Step 11: Commit**

```bash
git add server/api/connectors.py server/core/models.py tests/test_custom_connectors_api.py
git commit -m "feat: add custom OAuth MCP connector endpoints"
```

---

### Task 6: Generalize token refresh for custom + catalog connectors

**Files:**
- Modify: `server/connectors/store.py:92-142` (refresh_if_needed)
- Modify: `server/api/connectors.py` (callback's `refresh_if_needed` call — Google path)
- Test: `tests/test_connector_store.py` (extend)

**Interfaces:**
- Consumes: `oauth_helper.refresh_access_token` (Task 3).
- Produces: `refresh_if_needed(name, client_id, client_secret, token_url=...)` — `token_url`
  defaults to the Google token endpoint to preserve existing call sites.

- [ ] **Step 1: Write the failing test**

Append to `tests/test_connector_store.py`:

```python
@pytest.mark.asyncio
async def test_refresh_uses_supplied_token_url(tmp_db, monkeypatch):
    from server.connectors import store
    from server.connectors.store import save_tokens, refresh_if_needed
    # Token already expired so a refresh is forced.
    await save_tokens("linear", "custom", "old", "refresh-tok", -10, "")

    captured = {}
    async def fake_refresh(token_url, client_id, client_secret, refresh_token):
        captured["token_url"] = token_url
        return {"access_token": "new", "expires_in": 3600}
    monkeypatch.setattr(store.oauth, "refresh_access_token", fake_refresh)

    token = await refresh_if_needed(
        "linear", "cid", "sec", token_url="https://api.linear.app/oauth/token"
    )
    assert token == "new"
    assert captured["token_url"] == "https://api.linear.app/oauth/token"
```

- [ ] **Step 2: Run test to verify it fails**

Run: `uv run pytest tests/test_connector_store.py::test_refresh_uses_supplied_token_url -v`
Expected: FAIL (`refresh_if_needed() got an unexpected keyword argument 'token_url'`)

- [ ] **Step 3: Refactor `refresh_if_needed` to use the generic helper**

In `server/connectors/store.py`, add at the top with the other imports:

```python
from . import oauth
```

Replace `refresh_if_needed` (lines 92-142) with:

```python
async def refresh_if_needed(
    name: str,
    client_id: str,
    client_secret: str,
    token_url: str = "https://oauth2.googleapis.com/token",
) -> Optional[str]:
    """
    Return a valid access_token for *name*, refreshing via *token_url* if it
    expires within the next 5 minutes. Returns None if no tokens are stored.
    """
    tokens = await get_tokens(name)
    if not tokens:
        return None

    if tokens["expires_at"] - time.time() > 300:
        return tokens["access_token"]

    log.info("Refreshing access token for connector %s", name)
    try:
        data = await oauth.refresh_access_token(
            token_url, client_id, client_secret, tokens["refresh_token"]
        )
    except httpx.HTTPStatusError as exc:
        await mark_needs_reauth(name, True)
        log.warning(
            "Token refresh failed for %s (HTTP %s) — flagged needs_reauth",
            name, exc.response.status_code,
        )
        raise RuntimeError(
            f"'{name}' authorization has expired or been revoked. "
            f"Reconnect it in Settings → Connectors."
        ) from exc

    await save_tokens(
        name, tokens["provider"], data["access_token"],
        tokens["refresh_token"], data.get("expires_in", 3600),
        tokens.get("scopes") or "",
    )
    return data["access_token"]
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `uv run pytest tests/test_connector_store.py -v`
Expected: PASS (new test + all existing store tests)

- [ ] **Step 5: Commit**

```bash
git add server/connectors/store.py tests/test_connector_store.py
git commit -m "refactor: make token refresh endpoint-driven via oauth helper"
```

---

### Task 7: Frontend — types, API client, Add-Custom-Connector form

**Files:**
- Modify: `frontend/src/api/types.ts:76-89` (Connector type)
- Modify: `frontend/src/api/client.ts:102-108` (connectors API)
- Create: `frontend/src/components/AddCustomConnector.tsx`
- Modify: `frontend/src/components/ConnectorsTab.tsx`

**Interfaces:**
- Consumes: `POST /api/connectors/custom`, `GET /api/connectors/custom/{name}/auth`,
  `DELETE /api/connectors/{name}`.
- Produces: an "Add custom connector" form + custom connector cards reusing the existing
  OAuth connect+poll behaviour.

- [ ] **Step 1: Extend the `Connector` type**

In `frontend/src/api/types.ts`, change the `type` union and add `is_custom` on `Connector`:

```typescript
export interface Connector {
  name: string
  label: string
  description: string
  type: 'oauth' | 'npm' | 'remote' | 'custom'
  status: 'not_connected' | 'connected' | 'connecting' | 'error' | 'setup_required' | 'needs_reauth'
  tool_count: number
  missing_env_keys: string[]
  mcp_package: string
  default_args: string[]
  env_keys: string[]
  url: string
  is_custom?: boolean
  error?: string
}
```

- [ ] **Step 2: Add API client methods**

In `frontend/src/api/client.ts`, extend the `connectors` block (line 102):

```typescript
  connectors: {
    list: ()                => get<Connector[]>('/connectors'),
    authUrl: (name: string) => get<{ auth_url: string }>(`/connectors/${name}/auth`),
    customAuthUrl: (name: string) => get<{ auth_url: string }>(`/connectors/custom/${name}/auth`),
    addCustom: (body: {
      label: string; mcp_url: string; description?: string; transport?: string;
      auth_url?: string; token_url?: string; client_id?: string;
      client_secret?: string; scopes?: string;
    }) => post<{ needs_manual?: boolean; name: string; type?: string }>('/connectors/custom', body),
    connect: (name: string, token: string) =>
      post(`/connectors/${name}/connect`, { token }),
    disconnect: (name: string) => del<{ ok: boolean }>(`/connectors/${name}`),
  },
```

- [ ] **Step 3: Create the Add-Custom-Connector form component**

Create `frontend/src/components/AddCustomConnector.tsx`:

```tsx
import { useState } from 'react'
import { Plus, X } from 'lucide-react'
import { api } from '../api/client'

export function AddCustomConnector({ onAdded }: { onAdded: () => void }) {
  const [open, setOpen] = useState(false)
  const [label, setLabel] = useState('')
  const [mcpUrl, setMcpUrl] = useState('')
  const [showManual, setShowManual] = useState(false)
  const [manual, setManual] = useState({
    auth_url: '', token_url: '', client_id: '', client_secret: '', scopes: '',
  })
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')

  const reset = () => {
    setLabel(''); setMcpUrl(''); setShowManual(false)
    setManual({ auth_url: '', token_url: '', client_id: '', client_secret: '', scopes: '' })
    setError(''); setOpen(false)
  }

  const submit = async () => {
    setBusy(true); setError('')
    try {
      const body = { label, mcp_url: mcpUrl, ...(showManual ? manual : {}) }
      const res = await api.connectors.addCustom(body)
      if (res.needs_manual) {
        setShowManual(true)
        setError('This server does not advertise OAuth. Enter the OAuth details manually.')
        return
      }
      reset()
      onAdded()
    } catch (e: any) {
      setError(e.message ?? 'Failed to add connector')
    } finally {
      setBusy(false)
    }
  }

  if (!open) {
    return (
      <button
        onClick={() => setOpen(true)}
        className="flex items-center gap-1.5 w-full justify-center py-2 rounded-xl border border-dashed border-white/[0.12] hover:border-white/25 text-white/50 hover:text-white/80 text-xs font-medium transition-colors"
      >
        <Plus size={13} /> Add custom connector
      </button>
    )
  }

  return (
    <div className="rounded-xl border border-white/[0.1] bg-white/[0.03] p-4 space-y-2">
      <div className="flex items-center justify-between">
        <span className="text-white/85 text-sm font-medium">Add custom MCP connector</span>
        <button onClick={reset} className="text-white/40 hover:text-white/70"><X size={14} /></button>
      </div>
      <input className="input-field" placeholder="Name (e.g. Linear)"
        value={label} onChange={(e) => setLabel(e.target.value)} />
      <input className="input-field" placeholder="MCP server URL (https://…)"
        value={mcpUrl} onChange={(e) => setMcpUrl(e.target.value)} />

      {showManual && (
        <div className="space-y-2 border-t border-white/[0.07] pt-2">
          <p className="text-white/40 text-xs">Manual OAuth configuration</p>
          <input className="input-field" placeholder="Authorization URL"
            value={manual.auth_url} onChange={(e) => setManual({ ...manual, auth_url: e.target.value })} />
          <input className="input-field" placeholder="Token URL"
            value={manual.token_url} onChange={(e) => setManual({ ...manual, token_url: e.target.value })} />
          <input className="input-field" placeholder="Client ID"
            value={manual.client_id} onChange={(e) => setManual({ ...manual, client_id: e.target.value })} />
          <input className="input-field" placeholder="Client Secret (optional)" type="password"
            value={manual.client_secret} onChange={(e) => setManual({ ...manual, client_secret: e.target.value })} />
          <input className="input-field" placeholder="Scopes (space separated)"
            value={manual.scopes} onChange={(e) => setManual({ ...manual, scopes: e.target.value })} />
        </div>
      )}

      {error && <p className="text-amber-400/80 text-xs">{error}</p>}
      <div className="flex gap-2 pt-1">
        <button onClick={submit} disabled={busy || !label || !mcpUrl}
          className="flex-1 py-1.5 rounded-lg bg-accent hover:bg-accent/90 text-white text-xs font-medium transition-colors disabled:opacity-50">
          {busy ? 'Adding…' : showManual ? 'Save & continue' : 'Add'}
        </button>
        <button onClick={reset}
          className="py-1.5 px-3 rounded-lg bg-white/[0.06] hover:bg-white/[0.1] text-white/55 text-xs transition-colors">
          Cancel
        </button>
      </div>
    </div>
  )
}
```

- [ ] **Step 4: Render the form + support custom cards in `ConnectorsTab`**

In `frontend/src/components/ConnectorsTab.tsx`:

Add the import near the top:

```tsx
import { AddCustomConnector } from './AddCustomConnector'
```

Render the button above the connector list — inside the outer `div`, before the
`{connectors.map(...)}` (after the error line):

```tsx
      <AddCustomConnector onAdded={load} />
```

In `ConnectorCard`, make custom OAuth connectors reuse the OAuth flow. Change `connectOAuth`'s
auth-url call to pick the custom endpoint:

```tsx
      const { auth_url } = connector.type === 'custom'
        ? await api.connectors.customAuthUrl(connector.name)
        : await api.connectors.authUrl(connector.name)
```

Update the connect button's onClick so `custom` behaves like `oauth`:

```tsx
              if (connector.type === 'oauth' || connector.type === 'custom') connectOAuth()
              else setShowForm((v) => !v)
```

And the button label condition — treat `custom` like `oauth` for the "Connect" affordance:

```tsx
            ) : (connector.type === 'oauth' || connector.type === 'custom') ? (
              <><ExternalLink size={12} /> Connect</>
```

Add a "Custom" badge next to the label (after the existing `remote` badge block):

```tsx
            {connector.type === 'custom' && (
              <span className="text-[10px] text-fuchsia-400/70 bg-fuchsia-400/10 px-1.5 py-0.5 rounded-full">Custom</span>
            )}
```

- [ ] **Step 5: Verify the frontend builds**

Run: `cd frontend && npm run build`
Expected: build succeeds with no TypeScript errors.

- [ ] **Step 6: Manual smoke test**

Start the app (`./run.sh`), open Settings → Connectors, click **Add custom connector**,
enter a name + an MCP URL with manual OAuth fields, and confirm a new card appears with a
**Custom** badge and a **Connect** button. (Full OAuth round-trip requires a real provider.)

- [ ] **Step 7: Commit**

```bash
git add frontend/src/api/types.ts frontend/src/api/client.ts \
  frontend/src/components/AddCustomConnector.tsx frontend/src/components/ConnectorsTab.tsx
git commit -m "feat: add custom OAuth connector UI"
```

---

### Task 8: Update ARCHITECTURE.md

**Files:**
- Modify: `ARCHITECTURE.md`

- [ ] **Step 1: Document the new pieces**

Update `ARCHITECTURE.md` to reflect:
- New files: `server/connectors/oauth.py`, `server/connectors/discovery.py`,
  `server/connectors/custom_store.py`, `frontend/src/components/AddCustomConnector.tsx`
  (and `server/api/custom_connectors.py` if the split in Task 5 Step 10 happened).
- New DB table `custom_connectors`.
- New endpoints: `POST /api/connectors/custom`, `GET /api/connectors/custom/{name}/auth`.
- Note that the OAuth callback and token refresh are now endpoint-driven (no longer
  Google-only) and use PKCE.
- Updated file line counts for changed files.

- [ ] **Step 2: Run the full test suite**

Run: `uv run pytest -q`
Expected: all tests pass.

- [ ] **Step 3: Commit**

```bash
git add ARCHITECTURE.md
git commit -m "docs: document custom OAuth MCP connectors"
```

---

## Self-Review Notes

- **Spec coverage:** hybrid discovery → manual fallback (Tasks 4, 5); DB-table persistence +
  unified list (Tasks 1, 2, 5); PKCE always + optional secret (Tasks 3, 5); generic refresh
  (Task 6); duplicate-name 409, token-exchange error page, discovery-failure fallback (Task 5);
  300-line guard (Task 5 Step 10, dedicated `AddCustomConnector.tsx`); ARCHITECTURE update (Task 8).
- **Type consistency:** `discover_oauth(mcp_url, redirect_uri)` returns the dict consumed by
  Task 5; `refresh_if_needed(..., token_url=...)` signature used consistently; `is_custom`
  flag set in Task 5 and read in Task 7.
- **No placeholders:** every code step contains the full code.
