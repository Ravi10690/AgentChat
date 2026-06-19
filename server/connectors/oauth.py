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
    state: str | None = None,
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
    if state:
        params["state"] = state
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
