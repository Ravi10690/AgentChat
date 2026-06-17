# Connectors Feature — Design Spec
**Date:** 2026-04-10  
**Status:** Approved

---

## Overview

Add a first-class Connectors system to the agent chatbot. Users can connect popular services (Gmail, Google Calendar, GitHub, etc.) with one click, giving the agent access to new tools without manually configuring MCP servers.

Two connector types are supported:
- **OAuth connectors** — services like Gmail/Google Calendar that require browser-based login
- **npm connectors** — services like GitHub/Brave Search that require an API token

---

## Architecture

### New Files

| File | Purpose |
|------|---------|
| `server/connectors_api.py` | OAuth start/callback endpoints + connector list/disconnect |
| `server/connector_store.py` | Token CRUD against SQLite `connector_tokens` table |
| `server/connector_catalog.py` | Static catalog of all available connectors |
| `frontend/src/components/ConnectorsTab.tsx` | New catalog UI tab in Settings modal |

### Unchanged Files
- `agent/mcp/connector.py` — OAuth connectors register through existing `MCPConnectorManager` after auth
- `server/mcp_api.py` — npm connectors continue using existing MCP endpoints
- `server/database.py` — gets one new table added, no structural change

---

## Database

New table added to `chatbot.db` via `server/database.py`:

```sql
CREATE TABLE IF NOT EXISTS connector_tokens (
  name          TEXT PRIMARY KEY,   -- e.g. "gmail"
  provider      TEXT,               -- e.g. "google"
  access_token  TEXT NOT NULL,
  refresh_token TEXT NOT NULL,
  expires_at    INTEGER NOT NULL,   -- unix timestamp
  scopes        TEXT                -- space-separated scope list
);
```

---

## Connector Catalog

Defined statically in `server/connector_catalog.py`. Each entry:

```python
{
  "name": str,          # unique identifier, e.g. "gmail"
  "label": str,         # display name, e.g. "Gmail"
  "description": str,   # one-line description
  "type": "oauth" | "npm",
  "provider": str,      # "google" (OAuth only)
  "scopes": list[str],  # OAuth scopes (OAuth only)
  "mcp_package": str,   # npm package to spawn
  "env_keys": list[str],# required env var names
  "default_args": list[str],  # optional default args (npm only)
}
```

**Initial catalog (5 connectors):**

| Name | Type | MCP Package |
|------|------|-------------|
| gmail | oauth | `@gptscript-ai/mcp-server-gmail` |
| google-calendar | oauth | `@gptscript-ai/mcp-server-google-calendar` |
| github | npm | `@modelcontextprotocol/server-github` |
| brave-search | npm | `@modelcontextprotocol/server-brave-search` |
| filesystem | npm | `@modelcontextprotocol/server-filesystem` |

Adding a new connector in the future = one dict added to this list. No other code changes.

---

## Backend API

New endpoints in `server/connectors_api.py`:

| Method | Path | Purpose |
|--------|------|---------|
| `GET` | `/api/connectors` | List catalog + live connection status |
| `GET` | `/api/connectors/{name}/auth` | Get OAuth URL to open in browser |
| `GET` | `/api/connectors/{name}/callback` | OAuth callback (called by Google) |
| `DELETE` | `/api/connectors/{name}` | Disconnect + remove tokens |

### OAuth Flow

```
1. Frontend: GET /api/connectors/gmail/auth
   → returns { auth_url: "https://accounts.google.com/o/oauth2/auth?..." }

2. Frontend opens auth_url in new tab

3. User logs in + approves on Google

4. Google redirects to GET /api/connectors/gmail/callback?code=...
   → backend exchanges code for access_token + refresh_token
   → stores in connector_tokens table
   → checks expires_at, refreshes token if needed
   → spawns MCP server: npx @gptscript-ai/mcp-server-gmail
     with env: GMAIL_ACCESS_TOKEN=..., GMAIL_REFRESH_TOKEN=...
   → registers with MCPConnectorManager (existing)

5. Frontend polls /api/connectors every 2s while OAuth tab is open
   → detects connected status, stops polling, updates UI
```

### Token Refresh

Before spawning any OAuth MCP server, `connector_store.py` checks `expires_at`. If within 5 minutes of expiry, it calls Google's token refresh endpoint and updates the stored tokens.

### npm Connector Flow

npm connectors use the existing `POST /api/mcp/servers` endpoint unchanged. The ConnectorsTab passes through to `api.mcp.add()` with auto-filled command/args from the catalog.

---

## Environment Variables

User adds to `.env` to enable OAuth connectors:

```
GMAIL_CLIENT_ID=...
GMAIL_CLIENT_SECRET=...
GOOGLE_CALENDAR_CLIENT_ID=...
GOOGLE_CALENDAR_CLIENT_SECRET=...
```

If `GMAIL_CLIENT_ID` is missing, the Gmail card shows a "Setup required" badge and the Connect button is disabled.

---

## Frontend

### Settings Modal — New Tab

Tab order: General → Models → **Connectors** → MCP Connectors → Tools → Permissions

### ConnectorsTab Component

Displays a card for each catalog entry. Card states:

| State | Visual |
|-------|--------|
| `not_connected` | Connect button |
| `connecting` | Spinner |
| `connected` | Green dot + tool count + Disconnect button |
| `error` | Red dot + error message + Retry button |
| `setup_required` | Greyed out + "Setup required" badge (missing env vars) |

**OAuth connector interaction:**
1. User clicks Connect
2. Frontend calls `GET /api/connectors/{name}/auth`, gets `auth_url`
3. Opens `auth_url` in new tab
4. Polls `GET /api/connectors` every 2s
5. When status becomes `connected`, stops polling, updates card

**npm connector interaction:**
1. User clicks Connect
2. Inline form appears for required env vars (e.g. `GITHUB_TOKEN`)
3. User fills in token, clicks Connect
4. Calls existing `POST /api/mcp/servers` with catalog-defined command/args + env vars
5. Card updates to connected state

---

## Error Handling

- Missing env vars → card shows "Setup required", Connect disabled
- OAuth callback error → stored as error state, shown on card
- MCP server fails to spawn → warning shown, connector marked error (matches existing MCP behavior)
- Token refresh failure → connector marked disconnected, user prompted to reconnect

---

## Out of Scope

- HTTP/SSE transport for remote MCP servers (can be added later)
- Multi-user token isolation (single-user app for now)
- Connector-specific configuration UI beyond env vars and default args
