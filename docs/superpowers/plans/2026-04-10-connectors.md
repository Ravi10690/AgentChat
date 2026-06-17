# Connectors Feature Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add a first-class Connectors catalog — OAuth (Gmail, Google Calendar) and npm-based (GitHub, Brave Search, Filesystem) — so users can connect services with one click instead of manually configuring MCP servers.

**Architecture:** A static `connector_catalog.py` defines all connectors. OAuth connectors go through a FastAPI OAuth flow that stores tokens in a new `connector_tokens` SQLite table, then spawns the MCP server with tokens injected as env vars. npm connectors route through the existing MCP endpoint. A new `ConnectorsTab` component in the Settings modal shows all connectors with live status.

**Tech Stack:** Python 3.13 · FastAPI · aiosqlite · httpx · LangGraph MCPConnectorManager · React 18 · TypeScript · Zustand

---

## File Map

**New backend files:**
- `server/connector_catalog.py` — static list of all connectors (pure data, no logic)
- `server/connector_store.py` — token CRUD against `connector_tokens` SQLite table + Google token refresh
- `server/connectors_api.py` — `GET /api/connectors`, OAuth auth/callback, DELETE disconnect

**Modified backend files:**
- `server/database.py` — add `connector_tokens` table to `init_db()`
- `server/main.py` — register `connectors_router`
- `.env.example` — add Gmail and Google Calendar client ID/secret vars

**New frontend files:**
- `frontend/src/components/ConnectorsTab.tsx` — catalog UI with per-card connect/disconnect flows

**Modified frontend files:**
- `frontend/src/api/types.ts` — add `Connector` interface
- `frontend/src/api/client.ts` — add `api.connectors` namespace
- `frontend/src/store/store.ts` — add `'connectors'` to `SettingsTab` union
- `frontend/src/components/SettingsModal.tsx` — register Connectors tab + import `ConnectorsTab`

**New test files:**
- `tests/test_connector_store.py`
- `tests/test_connectors_api.py`

---

## Task 1: Add httpx dependency

**Files:**
- Modify: `pyproject.toml`

- [ ] **Step 1: Add httpx**

```bash
uv add httpx
```

Expected output: `Resolved ... Updated pyproject.toml`

- [ ] **Step 2: Verify**

```bash
uv run python -c "import httpx; print(httpx.__version__)"
```

Expected: a version string, no error.

---

## Task 2: Set up test infrastructure

**Files:**
- Create: `tests/__init__.py`
- Create: `tests/conftest.py`

- [ ] **Step 1: Add pytest + pytest-asyncio to dev deps**

```bash
uv add --dev pytest pytest-asyncio
```

- [ ] **Step 2: Create tests/__init__.py**

```python
```
(empty file)

- [ ] **Step 3: Create tests/conftest.py**

```python
import asyncio
import tempfile
import os
import pytest
import pytest_asyncio

import server.database as db_module
from server.database import init_db


@pytest_asyncio.fixture
async def tmp_db(tmp_path):
    """Patch DB_PATH to a temp file and initialize tables."""
    db_file = str(tmp_path / "test.db")
    original = db_module.DB_PATH
    db_module.DB_PATH = db_file
    await init_db()
    yield db_file
    db_module.DB_PATH = original
```

- [ ] **Step 4: Verify pytest runs**

```bash
uv run pytest tests/ -v
```

Expected: `no tests ran` or `0 passed` — no errors.

---

## Task 3: connector_catalog.py — static connector definitions

**Files:**
- Create: `server/connector_catalog.py`

- [ ] **Step 1: Create server/connector_catalog.py**

```python
"""Static catalog of all available connectors.

To add a new connector, append one dict to CATALOG. No other code changes needed.
"""

from typing import TypedDict


class ConnectorDef(TypedDict):
    name: str           # unique slug, e.g. "gmail"
    label: str          # display name, e.g. "Gmail"
    description: str
    type: str           # "oauth" | "npm"
    provider: str       # "google" | "" (npm connectors leave this empty)
    scopes: list[str]   # OAuth scopes (empty for npm)
    mcp_package: str    # npm package name to run via npx
    env_keys: list[str] # env vars required — first two are client_id/client_secret for OAuth
    default_args: list[str]  # extra CLI args passed to the MCP server


CATALOG: list[ConnectorDef] = [
    {
        "name": "gmail",
        "label": "Gmail",
        "description": "Read and send email via Gmail",
        "type": "oauth",
        "provider": "google",
        "scopes": [
            "https://www.googleapis.com/auth/gmail.modify",
            "https://www.googleapis.com/auth/gmail.readonly",
        ],
        "mcp_package": "@gptscript-ai/mcp-server-gmail",
        "env_keys": ["GMAIL_CLIENT_ID", "GMAIL_CLIENT_SECRET"],
        "default_args": [],
    },
    {
        "name": "google-calendar",
        "label": "Google Calendar",
        "description": "Read and create calendar events",
        "type": "oauth",
        "provider": "google",
        "scopes": [
            "https://www.googleapis.com/auth/calendar",
        ],
        "mcp_package": "@gptscript-ai/mcp-server-google-calendar",
        "env_keys": ["GOOGLE_CALENDAR_CLIENT_ID", "GOOGLE_CALENDAR_CLIENT_SECRET"],
        "default_args": [],
    },
    {
        "name": "github",
        "label": "GitHub",
        "description": "Access repos, PRs, and issues",
        "type": "npm",
        "provider": "",
        "scopes": [],
        "mcp_package": "@modelcontextprotocol/server-github",
        "env_keys": ["GITHUB_TOKEN"],
        "default_args": [],
    },
    {
        "name": "brave-search",
        "label": "Brave Search",
        "description": "Web search via Brave Search API",
        "type": "npm",
        "provider": "",
        "scopes": [],
        "mcp_package": "@modelcontextprotocol/server-brave-search",
        "env_keys": ["BRAVE_API_KEY"],
        "default_args": [],
    },
    {
        "name": "filesystem",
        "label": "Filesystem",
        "description": "Read/write local files",
        "type": "npm",
        "provider": "",
        "scopes": [],
        "mcp_package": "@modelcontextprotocol/server-filesystem",
        "env_keys": [],
        "default_args": ["~/Documents"],
    },
]

CATALOG_BY_NAME: dict[str, ConnectorDef] = {c["name"]: c for c in CATALOG}
```

- [ ] **Step 2: Verify import**

```bash
uv run python -c "from server.connector_catalog import CATALOG; print(len(CATALOG), 'connectors')"
```

Expected: `5 connectors`

---

## Task 4: Add connector_tokens table to database.py

**Files:**
- Modify: `server/database.py`

- [ ] **Step 1: Add the CREATE TABLE constant after `_CREATE_CONVERSATIONS`**

In `server/database.py`, after line 21 (`)`), add:

```python
_CREATE_CONNECTOR_TOKENS = """
CREATE TABLE IF NOT EXISTS connector_tokens (
    name          TEXT PRIMARY KEY,
    provider      TEXT,
    access_token  TEXT NOT NULL,
    refresh_token TEXT NOT NULL,
    expires_at    INTEGER NOT NULL,
    scopes        TEXT
)
"""
```

- [ ] **Step 2: Execute it in init_db()**

In `server/database.py`, in the `init_db()` function, add after the existing `await db.execute(_CREATE_CONVERSATIONS)` line:

```python
        await db.execute(_CREATE_CONNECTOR_TOKENS)
```

The full `init_db()` should now look like:

```python
async def init_db() -> None:
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(_CREATE_CONVERSATIONS)
        await db.execute(_CREATE_CONNECTOR_TOKENS)
        await db.commit()
```

- [ ] **Step 3: Write failing test**

Create `tests/test_connector_store.py`:

```python
import pytest
import pytest_asyncio
import aiosqlite
import server.database as db_module


@pytest.mark.asyncio
async def test_connector_tokens_table_created(tmp_db):
    """connector_tokens table must exist after init_db."""
    async with aiosqlite.connect(tmp_db) as db:
        async with db.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name='connector_tokens'"
        ) as cur:
            row = await cur.fetchone()
    assert row is not None, "connector_tokens table was not created"
```

- [ ] **Step 4: Run test — expect FAIL (table doesn't exist yet before applying changes)**

```bash
uv run pytest tests/test_connector_store.py::test_connector_tokens_table_created -v
```

If you applied the database.py changes first, it should PASS now. Expected: `PASSED`.

---

## Task 5: connector_store.py — token CRUD + Google token refresh

**Files:**
- Create: `server/connector_store.py`
- Modify: `tests/test_connector_store.py`

- [ ] **Step 1: Write failing tests first**

Add to `tests/test_connector_store.py`:

```python
import time
import pytest
import server.database as db_module
from server.connector_store import save_tokens, get_tokens, delete_tokens, list_connected


@pytest.mark.asyncio
async def test_save_and_get_tokens(tmp_db):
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
    await save_tokens("gmail", "google", "old_token", "ref", 3600, "")
    await save_tokens("gmail", "google", "new_token", "ref", 3600, "")
    result = await get_tokens("gmail")
    assert result["access_token"] == "new_token"


@pytest.mark.asyncio
async def test_get_tokens_missing(tmp_db):
    result = await get_tokens("nonexistent")
    assert result is None


@pytest.mark.asyncio
async def test_delete_tokens(tmp_db):
    await save_tokens("gmail", "google", "acc", "ref", 3600, "")
    deleted = await delete_tokens("gmail")
    assert deleted is True
    assert await get_tokens("gmail") is None


@pytest.mark.asyncio
async def test_delete_missing_returns_false(tmp_db):
    deleted = await delete_tokens("nonexistent")
    assert deleted is False


@pytest.mark.asyncio
async def test_list_connected(tmp_db):
    await save_tokens("gmail", "google", "a", "b", 3600, "")
    await save_tokens("google-calendar", "google", "c", "d", 3600, "")
    names = await list_connected()
    assert set(names) == {"gmail", "google-calendar"}
```

- [ ] **Step 2: Run tests — expect FAIL (module doesn't exist)**

```bash
uv run pytest tests/test_connector_store.py -v -k "not table_created"
```

Expected: `ImportError` or `ModuleNotFoundError`.

- [ ] **Step 3: Create server/connector_store.py**

```python
"""Token storage and Google OAuth token refresh for OAuth connectors."""

import time
from typing import Optional

import aiosqlite
import httpx

from agent.logger import get_logger
from .database import DB_PATH

log = get_logger("server.connector_store")


async def save_tokens(
    name: str,
    provider: str,
    access_token: str,
    refresh_token: str,
    expires_in: int,
    scopes: str,
) -> None:
    """Upsert OAuth tokens for a connector."""
    expires_at = int(time.time()) + expires_in
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(
            """
            INSERT INTO connector_tokens
                (name, provider, access_token, refresh_token, expires_at, scopes)
            VALUES (?, ?, ?, ?, ?, ?)
            ON CONFLICT(name) DO UPDATE SET
                access_token  = excluded.access_token,
                refresh_token = excluded.refresh_token,
                expires_at    = excluded.expires_at,
                scopes        = excluded.scopes
            """,
            (name, provider, access_token, refresh_token, expires_at, scopes),
        )
        await db.commit()


async def get_tokens(name: str) -> Optional[dict]:
    """Return stored tokens for a connector, or None if not found."""
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute(
            "SELECT * FROM connector_tokens WHERE name=?", (name,)
        ) as cur:
            row = await cur.fetchone()
    return dict(row) if row else None


async def delete_tokens(name: str) -> bool:
    """Delete stored tokens. Returns True if a row was deleted."""
    async with aiosqlite.connect(DB_PATH) as db:
        cur = await db.execute(
            "DELETE FROM connector_tokens WHERE name=?", (name,)
        )
        await db.commit()
        return cur.rowcount > 0


async def list_connected() -> list[str]:
    """Return names of all connectors that have stored tokens."""
    async with aiosqlite.connect(DB_PATH) as db:
        async with db.execute("SELECT name FROM connector_tokens") as cur:
            rows = await cur.fetchall()
    return [r[0] for r in rows]


async def refresh_if_needed(
    name: str,
    client_id: str,
    client_secret: str,
) -> Optional[str]:
    """
    Return a valid access_token for *name*, refreshing via Google if it
    expires within the next 5 minutes.  Returns None if no tokens are stored.
    """
    tokens = await get_tokens(name)
    if not tokens:
        return None

    if tokens["expires_at"] - time.time() > 300:
        return tokens["access_token"]

    log.info("Refreshing access token for connector %s", name)
    async with httpx.AsyncClient() as client:
        resp = await client.post(
            "https://oauth2.googleapis.com/token",
            data={
                "client_id": client_id,
                "client_secret": client_secret,
                "refresh_token": tokens["refresh_token"],
                "grant_type": "refresh_token",
            },
        )
        resp.raise_for_status()
        data = resp.json()

    await save_tokens(
        name,
        tokens["provider"],
        data["access_token"],
        tokens["refresh_token"],   # Google only rotates refresh token optionally
        data.get("expires_in", 3600),
        tokens.get("scopes") or "",
    )
    return data["access_token"]
```

- [ ] **Step 4: Run tests — expect PASS**

```bash
uv run pytest tests/test_connector_store.py -v
```

Expected: all tests `PASSED`.

---

## Task 6: connectors_api.py — list, OAuth auth/callback, disconnect

**Files:**
- Create: `server/connectors_api.py`
- Create: `tests/test_connectors_api.py`

- [ ] **Step 1: Write failing tests**

Create `tests/test_connectors_api.py`:

```python
import os
import pytest
from fastapi.testclient import TestClient
import server.database as db_module
from server.database import init_db


@pytest.fixture
def client(tmp_path, monkeypatch):
    """TestClient with a temp database and no real MCP manager."""
    import asyncio

    db_file = str(tmp_path / "test.db")
    monkeypatch.setattr(db_module, "DB_PATH", db_file)

    # Patch MCP manager so tests don't spawn real processes
    import server.connectors_api as api_mod
    import agent.mcp.connector as conn_mod

    class FakeMCPManager:
        def list_servers(self):
            return []
        async def connect_server(self, name, config):
            return {"name": name, "tools_loaded": 0, "tool_names": []}
        def disconnect_server(self, name):
            return True

    monkeypatch.setattr(api_mod, "mcp_manager", FakeMCPManager())
    monkeypatch.setattr(api_mod, "invalidate_graph", lambda: None)

    # Init DB synchronously via event loop
    asyncio.get_event_loop().run_until_complete(init_db())

    from fastapi import FastAPI
    app = FastAPI()
    from server.connectors_api import router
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


def test_list_connectors_not_connected_by_default(client):
    resp = client.get("/api/connectors")
    gmail = next(c for c in resp.json() if c["name"] == "gmail")
    assert gmail["status"] in ("not_connected", "setup_required")


def test_auth_url_for_unknown_connector(client):
    resp = client.get("/api/connectors/nonexistent/auth")
    assert resp.status_code == 404


def test_auth_url_for_npm_connector(client):
    resp = client.get("/api/connectors/github/auth")
    assert resp.status_code == 400  # npm connectors don't have OAuth


def test_disconnect_unknown_connector(client):
    resp = client.delete("/api/connectors/nonexistent")
    assert resp.status_code == 404
```

- [ ] **Step 2: Run tests — expect FAIL**

```bash
uv run pytest tests/test_connectors_api.py -v
```

Expected: `ImportError` (module doesn't exist yet).

- [ ] **Step 3: Create server/connectors_api.py**

```python
"""Connectors catalog + OAuth flow endpoints."""

import os
from urllib.parse import urlencode

import httpx
from fastapi import APIRouter, HTTPException
from fastapi.responses import HTMLResponse

from agent.graph import mcp_manager
from agent.logger import get_logger
from .connector_catalog import CATALOG, CATALOG_BY_NAME
from .connector_store import (
    save_tokens, get_tokens, delete_tokens,
    list_connected, refresh_if_needed,
)
from .graph_manager import invalidate_graph

log = get_logger("server.connectors_api")
router = APIRouter()

_GOOGLE_AUTH_URL = "https://accounts.google.com/o/oauth2/v2/auth"
_GOOGLE_TOKEN_URL = "https://oauth2.googleapis.com/token"
_REDIRECT_BASE = "http://localhost:8000/api/connectors"


def _missing_env_keys(defn: dict) -> list[str]:
    return [k for k in defn["env_keys"] if not os.getenv(k)]


def _connector_status(defn: dict, connected_oauth: set[str], mcp_names: set[str]) -> str:
    if _missing_env_keys(defn):
        return "setup_required"
    if defn["type"] == "oauth" and defn["name"] in connected_oauth:
        return "connected"
    if defn["type"] == "npm" and defn["name"] in mcp_names:
        return "connected"
    return "not_connected"


def _tool_count(defn: dict, mcp_servers: list) -> int:
    for s in mcp_servers:
        if s["name"] == defn["name"]:
            return s.get("tool_count", 0)
    return 0


@router.get("/connectors")
async def list_connectors():
    """Return catalog of all connectors merged with live connection status."""
    connected_oauth = set(await list_connected())
    mcp_servers = mcp_manager.list_servers()
    mcp_names = {s["name"] for s in mcp_servers}

    return [
        {
            "name": defn["name"],
            "label": defn["label"],
            "description": defn["description"],
            "type": defn["type"],
            "status": _connector_status(defn, connected_oauth, mcp_names),
            "tool_count": _tool_count(defn, mcp_servers),
            "missing_env_keys": _missing_env_keys(defn),
            "mcp_package": defn["mcp_package"],
            "default_args": defn["default_args"],
            "env_keys": defn["env_keys"],
        }
        for defn in CATALOG
    ]


@router.get("/connectors/{name}/auth")
async def get_auth_url(name: str):
    """Return the OAuth URL for the user to open in a browser tab."""
    defn = CATALOG_BY_NAME.get(name)
    if not defn:
        raise HTTPException(status_code=404, detail=f"Unknown connector '{name}'")
    if defn["type"] != "oauth":
        raise HTTPException(status_code=400, detail=f"'{name}' is not an OAuth connector")

    missing = _missing_env_keys(defn)
    if missing:
        raise HTTPException(
            status_code=400,
            detail=f"Missing env vars: {', '.join(missing)}",
        )

    client_id = os.getenv(defn["env_keys"][0])
    params = {
        "client_id": client_id,
        "redirect_uri": f"{_REDIRECT_BASE}/{name}/callback",
        "scope": " ".join(defn["scopes"]),
        "response_type": "code",
        "access_type": "offline",
        "prompt": "consent",
    }
    return {"auth_url": f"{_GOOGLE_AUTH_URL}?{urlencode(params)}"}


@router.get("/connectors/{name}/callback")
async def oauth_callback(name: str, code: str | None = None, error: str | None = None):
    """Google redirects here after user grants permission."""
    if error:
        log.warning("OAuth error for %s: %s", name, error)
        return HTMLResponse(
            f"<h1>Connection failed: {error}</h1>"
            "<script>window.close()</script>",
            status_code=400,
        )

    defn = CATALOG_BY_NAME.get(name)
    if not defn or defn["type"] != "oauth":
        raise HTTPException(status_code=404, detail="Unknown OAuth connector")

    client_id = os.getenv(defn["env_keys"][0], "")
    client_secret = os.getenv(defn["env_keys"][1], "")

    # Exchange code for tokens
    async with httpx.AsyncClient() as http:
        resp = await http.post(
            _GOOGLE_TOKEN_URL,
            data={
                "client_id": client_id,
                "client_secret": client_secret,
                "code": code,
                "redirect_uri": f"{_REDIRECT_BASE}/{name}/callback",
                "grant_type": "authorization_code",
            },
        )
        if resp.status_code != 200:
            log.error("Token exchange failed for %s: %s", name, resp.text)
            return HTMLResponse(
                "<h1>Token exchange failed. Check server logs.</h1>"
                "<script>window.close()</script>",
                status_code=500,
            )
        data = resp.json()

    await save_tokens(
        name,
        defn["provider"],
        data["access_token"],
        data.get("refresh_token", ""),
        data.get("expires_in", 3600),
        " ".join(defn["scopes"]),
    )

    # Refresh to ensure valid token, then spawn MCP server
    access_token = await refresh_if_needed(name, client_id, client_secret)
    env_key = name.upper().replace("-", "_") + "_ACCESS_TOKEN"
    config = {
        "command": "npx",
        "args": ["-y", defn["mcp_package"]] + defn["default_args"],
        "env": {env_key: access_token},
        "transport": "stdio",
    }

    try:
        await mcp_manager.connect_server(name, config)
        invalidate_graph()
        log.info("Connector %s connected via OAuth", name)
    except Exception as exc:
        log.warning("MCP server failed for %s after OAuth: %s", name, exc)

    return HTMLResponse(
        f"<h1>✓ {defn['label']} connected!</h1>"
        "<p>You can close this tab.</p>"
        "<script>window.close()</script>"
    )


@router.delete("/connectors/{name}")
async def disconnect_connector(name: str):
    """Disconnect a connector — removes tokens (OAuth) and unregisters from MCP."""
    defn = CATALOG_BY_NAME.get(name)
    if not defn:
        raise HTTPException(status_code=404, detail=f"Unknown connector '{name}'")

    # Remove OAuth tokens if present
    await delete_tokens(name)

    # Disconnect from MCP manager (works for both OAuth and npm connectors)
    mcp_manager.disconnect_server(name)
    invalidate_graph()

    return {"ok": True}
```

- [ ] **Step 4: Run tests — expect PASS**

```bash
uv run pytest tests/test_connectors_api.py -v
```

Expected: all tests `PASSED`.

---

## Task 7: Register connectors router in main.py + update .env.example

**Files:**
- Modify: `server/main.py`
- Modify: `.env.example` (create if missing)

- [ ] **Step 1: Add import to server/main.py**

In `server/main.py`, add after the existing router imports (around line 27):

```python
from .connectors_api import router as connectors_router
```

- [ ] **Step 2: Register the router**

In `server/main.py`, after `app.include_router(tools_router, prefix="/api")`, add:

```python
app.include_router(connectors_router, prefix="/api")
```

- [ ] **Step 3: Verify server starts**

```bash
uv run uvicorn server.main:app --port 8000 &
sleep 2
curl -s http://localhost:8000/api/connectors | python3 -m json.tool
kill %1
```

Expected: JSON array of 5 connector objects printed to terminal.

- [ ] **Step 4: Update .env.example**

Open `.env.example` (create it if it doesn't exist) and add:

```bash
# ── Google OAuth — register your app at https://console.cloud.google.com ──
# Authorized redirect URIs must include: http://localhost:8000/api/connectors/gmail/callback
#                                    and: http://localhost:8000/api/connectors/google-calendar/callback
GMAIL_CLIENT_ID=
GMAIL_CLIENT_SECRET=
GOOGLE_CALENDAR_CLIENT_ID=
GOOGLE_CALENDAR_CLIENT_SECRET=
```

---

## Task 8: TypeScript types + API client

**Files:**
- Modify: `frontend/src/api/types.ts`
- Modify: `frontend/src/api/client.ts`
- Modify: `frontend/src/store/store.ts`

- [ ] **Step 1: Add Connector type to types.ts**

In `frontend/src/api/types.ts`, append at the end:

```typescript
// ── Connectors ───────────────────────────────────────────────────────────────

export interface Connector {
  name: string
  label: string
  description: string
  type: 'oauth' | 'npm'
  status: 'not_connected' | 'connected' | 'connecting' | 'error' | 'setup_required'
  tool_count: number
  missing_env_keys: string[]
  mcp_package: string
  default_args: string[]
  env_keys: string[]
  error?: string
}
```

- [ ] **Step 2: Add connectors namespace to client.ts**

In `frontend/src/api/client.ts`, add the import at the top:

```typescript
import type {
  Conversation, Message, MCPServer, Tool, TokenStats, Connector,
} from './types'
```

Then add `connectors` to the `api` object, after the `tools` section:

```typescript
  connectors: {
    list: ()           => get<Connector[]>('/connectors'),
    authUrl: (name: string) => get<{ auth_url: string }>(`/connectors/${name}/auth`),
    disconnect: (name: string) => del<{ ok: boolean }>(`/connectors/${name}`),
  },
```

- [ ] **Step 3: Add 'connectors' to SettingsTab in store.ts**

In `frontend/src/store/store.ts`, change line 7 from:

```typescript
export type SettingsTab = 'general' | 'mcp' | 'tools' | 'permissions' | 'models'
```

to:

```typescript
export type SettingsTab = 'general' | 'models' | 'connectors' | 'mcp' | 'tools' | 'permissions'
```

- [ ] **Step 4: Verify TypeScript compiles**

```bash
cd frontend && npx tsc --noEmit
```

Expected: no errors.

---

## Task 9: ConnectorsTab.tsx — new catalog component

**Files:**
- Create: `frontend/src/components/ConnectorsTab.tsx`

- [ ] **Step 1: Create frontend/src/components/ConnectorsTab.tsx**

```tsx
import { useEffect, useRef, useState } from 'react'
import { Plug, CheckCircle, AlertCircle, Loader2, ExternalLink, Unplug } from 'lucide-react'
import { api } from '../api/client'
import type { Connector } from '../api/types'

export function ConnectorsTab() {
  const [connectors, setConnectors] = useState<Connector[]>([])
  const [error, setError] = useState('')

  const load = async () => {
    try {
      setConnectors(await api.connectors.list())
    } catch (e: any) {
      setError(e.message ?? 'Failed to load connectors')
    }
  }

  useEffect(() => { load() }, [])

  return (
    <div className="p-5 space-y-3">
      <p className="text-white/40 text-sm leading-relaxed">
        Connect services to give the agent access to your data and tools.
      </p>
      {error && <p className="text-red-400 text-xs">{error}</p>}
      {connectors.map((c) => (
        <ConnectorCard key={c.name} connector={c} onRefresh={load} />
      ))}
      {connectors.length === 0 && !error && (
        <p className="text-white/20 text-sm text-center py-4">Loading…</p>
      )}
    </div>
  )
}

/* ── Individual connector card ───────────────────────────────────────────── */

function ConnectorCard({
  connector: initial,
  onRefresh,
}: {
  connector: Connector
  onRefresh: () => void
}) {
  const [connector, setConnector] = useState(initial)
  const [showForm, setShowForm] = useState(false)
  const [envValues, setEnvValues] = useState<Record<string, string>>({})
  const [busy, setBusy] = useState(false)
  const [cardError, setCardError] = useState('')
  const pollRef = useRef<ReturnType<typeof setInterval> | null>(null)

  useEffect(() => { setConnector(initial) }, [initial])

  const stopPolling = () => {
    if (pollRef.current) { clearInterval(pollRef.current); pollRef.current = null }
  }

  // OAuth connect: open browser tab, poll for status
  const connectOAuth = async () => {
    setBusy(true); setCardError('')
    try {
      const { auth_url } = await api.connectors.authUrl(connector.name)
      window.open(auth_url, '_blank', 'width=600,height=700')

      setConnector((c) => ({ ...c, status: 'connecting' }))
      pollRef.current = setInterval(async () => {
        const list = await api.connectors.list()
        const updated = list.find((c) => c.name === connector.name)
        if (updated && updated.status === 'connected') {
          setConnector(updated)
          stopPolling()
          setBusy(false)
          onRefresh()
        }
      }, 2000)

      // Stop polling after 5 minutes regardless
      setTimeout(() => {
        if (pollRef.current) {
          stopPolling()
          setBusy(false)
          setConnector((c) => c.status === 'connecting' ? { ...c, status: 'not_connected' } : c)
        }
      }, 300_000)
    } catch (e: any) {
      setCardError(e.message ?? 'Failed to start OAuth')
      setBusy(false)
    }
  }

  // npm connect: collect env vars then call existing MCP endpoint
  const connectNpm = async () => {
    setBusy(true); setCardError('')
    try {
      await api.mcp.add(
        connector.name,
        'npx',
        ['-y', connector.mcp_package, ...connector.default_args],
        envValues,
      )
      setShowForm(false)
      setEnvValues({})
      onRefresh()
    } catch (e: any) {
      setCardError(e.message ?? 'Failed to connect')
    } finally {
      setBusy(false)
    }
  }

  const disconnect = async () => {
    setBusy(true); setCardError('')
    try {
      await api.connectors.disconnect(connector.name)
      onRefresh()
    } catch (e: any) {
      setCardError(e.message ?? 'Failed to disconnect')
    } finally {
      setBusy(false)
    }
  }

  const isConnected = connector.status === 'connected'
  const isSetupRequired = connector.status === 'setup_required'
  const isConnecting = connector.status === 'connecting'

  return (
    <div className={`rounded-xl border bg-white/[0.03] overflow-hidden transition-colors ${
      isConnected ? 'border-emerald-500/30' : 'border-white/[0.08]'
    }`}>
      <div className="flex items-center gap-3 px-4 py-3">
        {/* Status indicator */}
        <span className="shrink-0">
          {isConnected && <CheckCircle size={15} className="text-emerald-400" />}
          {isConnecting && <Loader2 size={15} className="text-blue-400 animate-spin" />}
          {connector.status === 'error' && <AlertCircle size={15} className="text-red-400" />}
          {(connector.status === 'not_connected' || isSetupRequired) && (
            <Plug size={15} className="text-white/20" />
          )}
        </span>

        {/* Name + description */}
        <div className="flex-1 min-w-0">
          <div className="flex items-center gap-2">
            <span className="text-white/85 text-sm font-medium">{connector.label}</span>
            {connector.type === 'oauth' && (
              <span className="text-[10px] text-blue-400/70 bg-blue-400/10 px-1.5 py-0.5 rounded-full">OAuth</span>
            )}
            {isSetupRequired && (
              <span className="text-[10px] text-amber-400/70 bg-amber-400/10 px-1.5 py-0.5 rounded-full">Setup required</span>
            )}
          </div>
          <div className="text-white/35 text-xs mt-0.5 truncate">{connector.description}</div>
          {isConnected && connector.tool_count > 0 && (
            <div className="text-emerald-400/60 text-xs mt-0.5">{connector.tool_count} tools available</div>
          )}
        </div>

        {/* Action button */}
        {isConnected ? (
          <button
            onClick={disconnect}
            disabled={busy}
            className="flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-white/[0.06] hover:bg-red-500/20 hover:text-red-400 text-white/50 text-xs transition-colors disabled:opacity-40"
          >
            <Unplug size={12} />
            Disconnect
          </button>
        ) : (
          <button
            onClick={() => {
              if (isSetupRequired || isConnecting) return
              if (connector.type === 'oauth') connectOAuth()
              else setShowForm((v) => !v)
            }}
            disabled={busy || isSetupRequired || isConnecting}
            title={isSetupRequired ? `Add to .env: ${connector.missing_env_keys.join(', ')}` : undefined}
            className="flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-accent/20 hover:bg-accent/40 text-accent text-xs font-medium transition-colors disabled:opacity-40 disabled:cursor-not-allowed"
          >
            {isConnecting ? (
              <><Loader2 size={12} className="animate-spin" /> Connecting…</>
            ) : connector.type === 'oauth' ? (
              <><ExternalLink size={12} /> Connect</>
            ) : (
              'Connect'
            )}
          </button>
        )}
      </div>

      {/* npm env var form */}
      {showForm && connector.type === 'npm' && !isConnected && (
        <div className="border-t border-white/[0.07] px-4 pb-4 pt-3 space-y-2">
          {connector.env_keys.map((key) => (
            <input
              key={key}
              className="input-field"
              placeholder={key}
              type="password"
              value={envValues[key] ?? ''}
              onChange={(e) => setEnvValues((v) => ({ ...v, [key]: e.target.value }))}
            />
          ))}
          {cardError && <p className="text-red-400 text-xs">{cardError}</p>}
          <div className="flex gap-2 pt-1">
            <button
              onClick={connectNpm}
              disabled={busy}
              className="flex-1 py-1.5 rounded-lg bg-accent hover:bg-accent/90 text-white text-xs font-medium transition-colors disabled:opacity-50"
            >
              {busy ? 'Connecting…' : 'Connect'}
            </button>
            <button
              onClick={() => { setShowForm(false); setCardError('') }}
              className="py-1.5 px-3 rounded-lg bg-white/[0.06] hover:bg-white/[0.1] text-white/55 text-xs transition-colors"
            >
              Cancel
            </button>
          </div>
        </div>
      )}

      {/* Error display */}
      {cardError && !showForm && (
        <div className="border-t border-white/[0.07] px-4 py-2">
          <p className="text-red-400 text-xs">{cardError}</p>
        </div>
      )}

      {/* Setup required hint */}
      {isSetupRequired && (
        <div className="border-t border-white/[0.07] px-4 py-2">
          <p className="text-amber-400/60 text-xs">
            Add to <code className="font-mono">.env</code>:{' '}
            {connector.missing_env_keys.join(', ')}
          </p>
        </div>
      )}
    </div>
  )
}
```

- [ ] **Step 2: Verify TypeScript compiles**

```bash
cd frontend && npx tsc --noEmit
```

Expected: no errors.

---

## Task 10: Add Connectors tab to SettingsModal.tsx

**Files:**
- Modify: `frontend/src/components/SettingsModal.tsx`

- [ ] **Step 1: Add import**

In `frontend/src/components/SettingsModal.tsx`, add to the existing imports:

```typescript
import { ConnectorsTab } from './ConnectorsTab'
```

Also add `Cable` to the lucide-react imports (for the tab icon):

```typescript
import {
  X, Bot, Plug, Wrench, Key, Settings,
  Plus, Trash2, ChevronDown, ChevronRight, Zap, Globe, FileText, Cpu, Cable,
} from 'lucide-react'
```

- [ ] **Step 2: Add 'connectors' to SettingsTab type in store.ts (already done in Task 8)**

Verify `SettingsTab` in `store.ts` includes `'connectors'` — should already be done from Task 8.

- [ ] **Step 3: Add Connectors tab to the TABS array**

In `SettingsModal.tsx`, change the `TABS` array from:

```typescript
const TABS: { id: SettingsTab; label: string; icon: React.ReactNode }[] = [
  { id: 'general',     label: 'General',        icon: <Settings size={14} /> },
  { id: 'models',      label: 'Models',         icon: <Cpu size={14} /> },
  { id: 'mcp',         label: 'MCP Connectors', icon: <Plug size={14} /> },
  { id: 'tools',       label: 'Tools',          icon: <Wrench size={14} /> },
  { id: 'permissions', label: 'Permissions',    icon: <Key size={14} /> },
]
```

to:

```typescript
const TABS: { id: SettingsTab; label: string; icon: React.ReactNode }[] = [
  { id: 'general',     label: 'General',        icon: <Settings size={14} /> },
  { id: 'models',      label: 'Models',         icon: <Cpu size={14} /> },
  { id: 'connectors',  label: 'Connectors',     icon: <Cable size={14} /> },
  { id: 'mcp',         label: 'MCP Connectors', icon: <Plug size={14} /> },
  { id: 'tools',       label: 'Tools',          icon: <Wrench size={14} /> },
  { id: 'permissions', label: 'Permissions',    icon: <Key size={14} /> },
]
```

- [ ] **Step 4: Add ConnectorsTab to the content area**

In `SettingsModal.tsx`, find the content rendering block and add:

```typescript
{settingsTab === 'connectors'  && <ConnectorsTab />}
```

The full block should now be:

```typescript
{settingsTab === 'general'     && <GeneralTab />}
{settingsTab === 'models'      && <ModelsTab />}
{settingsTab === 'connectors'  && <ConnectorsTab />}
{settingsTab === 'mcp'         && <MCPTab />}
{settingsTab === 'tools'       && <ToolsTab />}
{settingsTab === 'permissions' && <PermissionsTab />}
```

- [ ] **Step 5: Verify TypeScript compiles**

```bash
cd frontend && npx tsc --noEmit
```

Expected: no errors.

- [ ] **Step 6: Start both servers and smoke-test**

```bash
# Terminal 1
uv run uvicorn server.main:app --reload --port 8000

# Terminal 2
cd frontend && npm run dev
```

Open `http://localhost:5173`, click Settings, click **Connectors** tab. You should see 5 connector cards. Gmail and Google Calendar should show "Setup required" unless you've added env vars to `.env`.

---

## Task 11: Run all tests

- [ ] **Step 1: Run full test suite**

```bash
uv run pytest tests/ -v
```

Expected: all tests `PASSED`, no failures.

---

## Notes for Google Cloud Setup

To use Gmail and Google Calendar connectors, the user must:

1. Go to [console.cloud.google.com](https://console.cloud.google.com)
2. Create a project → Enable **Gmail API** and **Google Calendar API**
3. Create OAuth 2.0 credentials (type: Web application)
4. Add authorized redirect URIs:
   - `http://localhost:8000/api/connectors/gmail/callback`
   - `http://localhost:8000/api/connectors/google-calendar/callback`
5. Copy client ID and client secret into `.env`

> **Note:** The npm packages `@gptscript-ai/mcp-server-gmail` and `@gptscript-ai/mcp-server-google-calendar` should be verified to exist on npm before Task 3. If they don't, substitute with the actual package names — only `connector_catalog.py` needs updating.
