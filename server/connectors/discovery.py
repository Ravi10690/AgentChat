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
