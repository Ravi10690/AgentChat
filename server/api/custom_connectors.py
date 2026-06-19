"""Helpers for custom OAuth MCP connectors.

This module holds the logic behind the custom-connector endpoints (defined on
the connectors router): slug generation, PKCE auth-URL building, the create
flow, and the OAuth callback. Keeping it here keeps ``connectors.py`` under the
300-line limit. It exposes plain functions — the routes live in
``connectors.py`` so they share that module's router and patchable
``mcp_manager`` / ``discover_oauth`` attributes.
"""

import os
import re
import secrets
from typing import Awaitable, Callable, Optional

from fastapi import HTTPException
from fastapi.responses import HTMLResponse

from agent.core.graph import mcp_manager
from agent.logger import get_logger
from ..connectors import oauth as oauth_helper
from ..connectors.catalog import CATALOG_BY_NAME
from ..connectors.custom_store import save_custom_connector, get_custom_connector, list_custom_connectors
from ..connectors.store import save_tokens, refresh_if_needed
from ..core.database import save_oauth_state, pop_oauth_state
from ..core.graph_manager import invalidate_graph
from ..core.models import AddCustomConnectorRequest

log = get_logger("server.custom_connectors")

_REDIRECT_BASE = os.getenv("OAUTH_REDIRECT_BASE", "http://localhost:8000/api/connectors")

_CSRF_ERROR = HTMLResponse(
    "<h1>OAuth state check failed (possible CSRF) — please retry the connection.</h1>"
    "<script>window.close()</script>",
    status_code=400,
)


def slugify(label: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", label.strip().lower()).strip("-")
    return slug or "connector"


def custom_mcp_config(defn: dict, access_token: str) -> dict:
    return {
        "url": defn["mcp_url"],
        "transport": defn.get("transport", "http"),
        "headers": {"Authorization": f"Bearer {access_token}"},
    }


def custom_persist_config(defn: dict) -> dict:
    """Config saved to disk for a custom connector — no token, just a marker."""
    return {
        "url": defn["mcp_url"],
        "transport": defn.get("transport", "http"),
        "oauth": "custom",
    }


async def connect_custom_connector(name: str) -> bool:
    """Refresh the token and (re)connect a custom connector's MCP server.

    Returns True if connected, False if there are no stored tokens to use.
    The live bearer token is passed only in-memory; only a token-free marker
    config is persisted to mcp_config.json.
    """
    defn = await get_custom_connector(name)
    if not defn:
        return False
    token = await refresh_if_needed(
        name, defn["client_id"], defn["client_secret"], token_url=defn["token_url"]
    )
    if not token:
        return False
    await mcp_manager.connect_server(
        name,
        custom_mcp_config(defn, token),
        persist_config=custom_persist_config(defn),
    )
    invalidate_graph()
    log.info("Custom connector %s connected (token refreshed)", name)
    return True


async def reconnect_custom_connectors() -> None:
    """On startup, reconnect all custom connectors with freshly-refreshed tokens."""
    for cdef in await list_custom_connectors():
        try:
            await connect_custom_connector(cdef["name"])
        except Exception as exc:
            log.warning("Custom connector %s reconnect failed: %s", cdef["name"], exc)


async def make_pkce_auth_url(defn: dict) -> str:
    """Build a PKCE auth URL for a custom connector and persist its CSRF state.

    The anti-CSRF ``state`` and PKCE verifier are stored in the DB (single-use,
    TTL'd) so they survive restarts and are safe across worker processes.
    """
    name = defn["name"]
    state = secrets.token_urlsafe(32)
    verifier, challenge = oauth_helper.make_pkce()
    await save_oauth_state(state, name, verifier)
    return oauth_helper.build_auth_url(
        defn["auth_url"],
        defn["client_id"],
        f"{_REDIRECT_BASE}/{name}/callback",
        defn["scopes"].split() if defn["scopes"] else [],
        challenge,
        state=state,
    )


async def create_custom_connector(
    req: AddCustomConnectorRequest,
    discover: Callable[[str, str], Awaitable[Optional[dict]]],
) -> dict:
    """Create a custom connector via auto-discovery or manual OAuth fields.

    *discover* is injected (rather than imported here) so the connectors module
    owns the patchable ``discover_oauth`` attribute the tests monkeypatch.
    """
    name = slugify(req.label)
    if CATALOG_BY_NAME.get(name) or await get_custom_connector(name):
        raise HTTPException(status_code=409, detail=f"Connector '{name}' already exists")

    redirect_uri = f"{_REDIRECT_BASE}/{name}/callback"
    discovered = await discover(req.mcp_url, redirect_uri)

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

    await save_custom_connector({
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
    })
    return {
        "name": name, "label": req.label, "description": req.description,
        "type": "custom", "status": "not_connected", "is_custom": True,
    }


async def custom_oauth_callback(defn: dict, code: str | None, state: str | None):
    """Handle token exchange + MCP connect for a custom connector OAuth redirect."""
    name = defn["name"]
    record = await pop_oauth_state(state) if state else None
    if not record or record["connector_name"] != name:
        log.warning("OAuth state validation failed for custom %s", name)
        return _CSRF_ERROR
    verifier = record["code_verifier"]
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
        await connect_custom_connector(name)
    except Exception as exc:
        log.warning("MCP server failed for custom %s: %s", name, exc)

    return HTMLResponse(
        f"<h1>✓ {defn['label']} connected!</h1>"
        "<p>You can close this tab.</p>"
        "<script>window.close()</script>"
    )
