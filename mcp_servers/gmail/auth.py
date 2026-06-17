"""Gmail OAuth token management — reads from the project SQLite DB and refreshes when needed."""

import os
import sqlite3
import time
from pathlib import Path

import httpx


def _db_path() -> str:
    return os.environ.get("DB_PATH", str(Path(__file__).parent.parent.parent / "chatbot.db"))


def get_access_token() -> str:
    """Return a valid Gmail access token, refreshing via Google if within 5 minutes of expiry."""
    conn = sqlite3.connect(_db_path())
    try:
        row = conn.execute(
            "SELECT access_token, refresh_token, expires_at FROM connector_tokens WHERE name='gmail'"
        ).fetchone()
    finally:
        conn.close()

    if not row:
        raise RuntimeError(
            "Gmail is not authenticated. Connect Gmail in the app settings first."
        )

    access_token, refresh_token, expires_at = row

    if time.time() < expires_at - 300:
        return access_token

    return _refresh_token(refresh_token)


def _refresh_token(refresh_token: str) -> str:
    """Exchange a refresh token for a new access token and persist it."""
    client_id = os.environ.get("GMAIL_CLIENT_ID", "")
    client_secret = os.environ.get("GMAIL_CLIENT_SECRET", "")

    if not client_id or not client_secret:
        raise RuntimeError("GMAIL_CLIENT_ID and GMAIL_CLIENT_SECRET must be set in the environment.")

    resp = httpx.post(
        "https://oauth2.googleapis.com/token",
        data={
            "client_id": client_id,
            "client_secret": client_secret,
            "refresh_token": refresh_token,
            "grant_type": "refresh_token",
        },
        timeout=10,
    )
    if resp.status_code != 200:
        # Refresh token is dead (expired/revoked). Flag for reconnect so the UI
        # surfaces "needs_reauth", and raise a clear, actionable message.
        try:
            c = sqlite3.connect(_db_path())
            c.execute("UPDATE connector_tokens SET needs_reauth=1 WHERE name='gmail'")
            c.commit()
            c.close()
        except Exception:
            pass
        raise RuntimeError(
            "Gmail authorization has expired or been revoked. "
            "Reconnect Gmail in Settings → Connectors to continue."
        )
    data = resp.json()

    new_token = data["access_token"]
    new_expires_at = int(time.time()) + data.get("expires_in", 3600)

    conn = sqlite3.connect(_db_path())
    try:
        conn.execute(
            "UPDATE connector_tokens SET access_token=?, expires_at=? WHERE name='gmail'",
            (new_token, new_expires_at),
        )
        conn.commit()
    finally:
        conn.close()

    return new_token
