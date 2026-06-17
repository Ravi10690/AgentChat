"""Token storage and Google OAuth token refresh for OAuth connectors."""

import time
from typing import Optional

import aiosqlite
import httpx

from agent.logger import get_logger
from ..core.database import DB_PATH

log = get_logger("server.connector_store")


async def save_tokens(
    name: str,
    provider: str,
    access_token: str,
    refresh_token: str,
    expires_in: int,
    scopes: str,
) -> None:
    """Upsert OAuth tokens for a connector (clears any needs_reauth flag)."""
    expires_at = int(time.time()) + expires_in
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(
            """
            INSERT INTO connector_tokens
                (name, provider, access_token, refresh_token, expires_at, scopes, needs_reauth)
            VALUES (?, ?, ?, ?, ?, ?, 0)
            ON CONFLICT(name) DO UPDATE SET
                access_token  = excluded.access_token,
                refresh_token = excluded.refresh_token,
                expires_at    = excluded.expires_at,
                scopes        = excluded.scopes,
                needs_reauth  = 0
            """,
            (name, provider, access_token, refresh_token, expires_at, scopes),
        )
        await db.commit()


async def mark_needs_reauth(name: str, flag: bool = True) -> None:
    """Flag (or clear) a connector as needing re-authentication."""
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(
            "UPDATE connector_tokens SET needs_reauth=? WHERE name=?",
            (1 if flag else 0, name),
        )
        await db.commit()


async def list_needs_reauth() -> list[str]:
    """Return names of connectors whose token refresh has failed."""
    async with aiosqlite.connect(DB_PATH) as db:
        async with db.execute(
            "SELECT name FROM connector_tokens WHERE needs_reauth=1"
        ) as cur:
            rows = await cur.fetchall()
    return [r[0] for r in rows]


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
    expires within the next 5 minutes. Returns None if no tokens are stored.
    """
    tokens = await get_tokens(name)
    if not tokens:
        return None

    if tokens["expires_at"] - time.time() > 300:
        return tokens["access_token"]

    log.info("Refreshing access token for connector %s", name)
    try:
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
    except httpx.HTTPStatusError as exc:
        # invalid_grant etc. → the refresh token is dead; flag for reconnect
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
        name,
        tokens["provider"],
        data["access_token"],
        tokens["refresh_token"],  # Google only rotates refresh token optionally
        data.get("expires_in", 3600),
        tokens.get("scopes") or "",
    )
    return data["access_token"]
