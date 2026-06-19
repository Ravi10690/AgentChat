"""Connectors catalog + OAuth flow endpoints (catalog + custom)."""

import os
import secrets
from urllib.parse import urlencode

import httpx
from fastapi import APIRouter, HTTPException
from fastapi.responses import HTMLResponse

from agent.core.graph import mcp_manager
from agent.logger import get_logger
from ..core.models import RemoteConnectRequest, AddCustomConnectorRequest
from ..connectors.catalog import CATALOG, CATALOG_BY_NAME
from ..connectors.store import (
    save_tokens, delete_tokens,
    list_connected, refresh_if_needed, list_needs_reauth,
)
from ..connectors.custom_store import (
    get_custom_connector, list_custom_connectors, delete_custom_connector,
)
from ..connectors.discovery import discover_oauth
from ..core.database import save_oauth_state, pop_oauth_state
from ..core.graph_manager import invalidate_graph
from .custom_connectors import (
    create_custom_connector, make_pkce_auth_url, custom_oauth_callback,
)

log = get_logger("server.connectors_api")
router = APIRouter()

_GOOGLE_AUTH_URL = "https://accounts.google.com/o/oauth2/v2/auth"
_GOOGLE_TOKEN_URL = "https://oauth2.googleapis.com/token"
_REDIRECT_BASE = os.getenv("OAUTH_REDIRECT_BASE", "http://localhost:8000/api/connectors")


def _missing_env_keys(defn: dict) -> list[str]:
    return [k for k in defn["env_keys"] if not os.getenv(k)]


def _connector_status(
    defn: dict, connected_oauth: set[str], mcp_names: set[str], reauth_names: set[str]
) -> str:
    if defn["type"] != "remote" and _missing_env_keys(defn):
        return "setup_required"
    if defn["type"] == "oauth" and defn["name"] in connected_oauth:
        return "needs_reauth" if defn["name"] in reauth_names else "connected"
    if defn["type"] in ("npm", "remote") and defn["name"] in mcp_names:
        return "connected"
    return "not_connected"


def _tool_count(defn: dict, mcp_servers: list) -> int:
    for s in mcp_servers:
        if s["name"] == defn["name"]:
            return s.get("tool_count", 0)
    return 0


@router.get("/connectors")
async def list_connectors():
    """Return catalog + custom connectors merged with live connection status."""
    connected_oauth = set(await list_connected())
    reauth_names = set(await list_needs_reauth())
    mcp_servers = mcp_manager.list_servers()
    mcp_names = {s["name"] for s in mcp_servers}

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


@router.post("/connectors/custom")
async def add_custom_connector(req: AddCustomConnectorRequest):
    """Create a custom OAuth MCP connector via auto-discovery or manual fields."""
    return await create_custom_connector(req, discover_oauth)


@router.get("/connectors/custom/{name}/auth")
async def get_custom_auth_url(name: str):
    """Build the PKCE authorization URL for a custom connector."""
    defn = await get_custom_connector(name)
    if not defn:
        raise HTTPException(status_code=404, detail=f"Unknown custom connector '{name}'")
    return {"auth_url": await make_pkce_auth_url(defn)}


@router.get("/connectors/{name}/auth")
async def get_auth_url(name: str):
    """Return the OAuth URL for the user to open in a browser tab."""
    custom = await get_custom_connector(name)
    if custom:
        return {"auth_url": await make_pkce_auth_url(custom)}

    defn = CATALOG_BY_NAME.get(name)
    if not defn:
        raise HTTPException(status_code=404, detail=f"Unknown connector '{name}'")
    if defn["type"] != "oauth":
        raise HTTPException(status_code=400, detail=f"'{name}' is not an OAuth connector")

    missing = _missing_env_keys(defn)
    if missing:
        raise HTTPException(status_code=400, detail=f"Missing env vars: {', '.join(missing)}")

    state = secrets.token_urlsafe(32)
    await save_oauth_state(state, name)
    params = {
        "client_id": os.getenv(defn["env_keys"][0]),
        "redirect_uri": f"{_REDIRECT_BASE}/{name}/callback",
        "scope": " ".join(defn["scopes"]),
        "response_type": "code",
        "access_type": "offline",
        "prompt": "consent",
        "state": state,
    }
    return {"auth_url": f"{_GOOGLE_AUTH_URL}?{urlencode(params)}"}


@router.get("/connectors/{name}/callback")
async def oauth_callback(
    name: str,
    code: str | None = None,
    error: str | None = None,
    state: str | None = None,
):
    """OAuth provider redirects here after the user grants permission."""
    if error:
        log.warning("OAuth error for %s: %s", name, error)
        return HTMLResponse(
            f"<h1>Connection failed: {error}</h1>"
            "<script>window.close()</script>",
            status_code=400,
        )

    custom = await get_custom_connector(name)
    if custom:
        return await custom_oauth_callback(custom, code, state)

    defn = CATALOG_BY_NAME.get(name)
    if not defn or defn["type"] != "oauth":
        raise HTTPException(status_code=404, detail="Unknown OAuth connector")

    record = await pop_oauth_state(state) if state else None
    if not record or record["connector_name"] != name:
        log.warning("OAuth state validation failed for %s", name)
        return HTMLResponse(
            "<h1>OAuth state check failed (possible CSRF) — please retry.</h1>"
            "<script>window.close()</script>",
            status_code=400,
        )

    client_id = os.getenv(defn["env_keys"][0], "")
    client_secret = os.getenv(defn["env_keys"][1], "")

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
        name, defn["provider"], data["access_token"],
        data.get("refresh_token", ""), data.get("expires_in", 3600),
        " ".join(defn["scopes"]),
    )

    access_token = await refresh_if_needed(name, client_id, client_secret)
    if defn.get("python_module"):
        config = {
            "command": "uv",
            "args": ["run", "python", "-m", defn["python_module"]],
            "env": {},
            "transport": "stdio",
        }
    else:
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


@router.post("/connectors/{name}/connect")
async def connect_remote_connector(name: str, req: RemoteConnectRequest):
    """Connect a catalog remote connector by SSE URL, with an optional bearer token."""
    defn = CATALOG_BY_NAME.get(name)
    if not defn:
        raise HTTPException(status_code=404, detail=f"Unknown connector '{name}'")
    if defn["type"] != "remote":
        raise HTTPException(status_code=400, detail=f"'{name}' is not a remote connector")

    url = defn.get("url", "")
    if not url:
        raise HTTPException(status_code=400, detail=f"Connector '{name}' has no URL configured")

    headers: dict[str, str] = {}
    if req.token:
        headers["Authorization"] = f"Bearer {req.token}"

    try:
        result = await mcp_manager.connect_server(name, {"url": url, "headers": headers})
        invalidate_graph()
        log.info("Remote connector %s connected via SSE", name)
        return result
    except Exception as exc:
        log.warning("Remote MCP connect failed for %s: %s", name, exc)
        raise HTTPException(status_code=500, detail=str(exc))


@router.delete("/connectors/{name}")
async def disconnect_connector(name: str):
    """Disconnect a connector — removes tokens (OAuth) and unregisters from MCP."""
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
