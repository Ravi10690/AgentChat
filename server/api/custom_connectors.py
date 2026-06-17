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
from typing import Awaitable, Callable, Optional

from fastapi import HTTPException
from fastapi.responses import HTMLResponse

from agent.core.graph import mcp_manager
from agent.logger import get_logger
from ..connectors import oauth as oauth_helper
from ..connectors.catalog import CATALOG_BY_NAME
from ..connectors.custom_store import save_custom_connector, get_custom_connector
from ..connectors.store import save_tokens
from ..core.graph_manager import invalidate_graph
from ..core.models import AddCustomConnectorRequest

log = get_logger("server.custom_connectors")

_REDIRECT_BASE = os.getenv("OAUTH_REDIRECT_BASE", "http://localhost:8000/api/connectors")

# In-memory PKCE verifiers keyed by connector name (cleared on callback).
_PKCE_VERIFIERS: dict[str, str] = {}


def slugify(label: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", label.strip().lower()).strip("-")
    return slug or "connector"


def custom_mcp_config(defn: dict, access_token: str) -> dict:
    return {
        "url": defn["mcp_url"],
        "transport": defn.get("transport", "http"),
        "headers": {"Authorization": f"Bearer {access_token}"},
    }


def make_pkce_auth_url(defn: dict) -> str:
    """Build and store a PKCE auth URL for the given custom connector definition."""
    name = defn["name"]
    verifier, challenge = oauth_helper.make_pkce()
    _PKCE_VERIFIERS[name] = verifier
    return oauth_helper.build_auth_url(
        defn["auth_url"],
        defn["client_id"],
        f"{_REDIRECT_BASE}/{name}/callback",
        defn["scopes"].split() if defn["scopes"] else [],
        challenge,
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


async def custom_oauth_callback(defn: dict, code: str | None):
    """Handle token exchange + MCP connect for a custom connector OAuth redirect."""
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
        await mcp_manager.connect_server(name, custom_mcp_config(defn, data["access_token"]))
        invalidate_graph()
        log.info("Custom connector %s connected via OAuth", name)
    except Exception as exc:
        log.warning("MCP server failed for custom %s: %s", name, exc)

    return HTMLResponse(
        f"<h1>✓ {defn['label']} connected!</h1>"
        "<p>You can close this tab.</p>"
        "<script>window.close()</script>"
    )
